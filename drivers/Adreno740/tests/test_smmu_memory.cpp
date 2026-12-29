/* SPDX-License-Identifier: MIT */
/* Real XNU memory adapter plus real table builder/auditor; IOKit peers only. */
#include "XnuMemoryFixture.h"
#include "NativeAdrenoSmmuMemory.h"
#include <cstdio>
#define CHECK(x) do {if(!(x)){std::fprintf(stderr,"line %d: %s\n",__LINE__,#x);std::exit(1);}}while(0)
IOReturn NativeAdrenoQueryCpu4K(NativeAdrenoCpuState *out)
{CHECK(out);*out={};return kIOReturnSuccess;}
IOReturn NativeAdrenoMaintainOwnedPages(void *mapping,size_t bytes,NativeAdrenoCacheOperation op)
{
    CHECK(mapping && bytes && !(((uintptr_t)mapping|bytes)&4095));
    CHECK(op==NativeAdrenoClean);++fixture.cache_calls;
    return fixture.cache_calls==fixture.cache_fail_call?kIOReturnIOError:kIOReturnSuccess;
}
void NativeAdrenoNotePhase(unsigned,size_t) {}
int main()
{
    unsigned profiles=0;
    for(unsigned bits=32;bits<=48;++bits)for(unsigned upper=0;upper<2;++upper) {
        NativeAdrenoTablePages pages;ArmSmmu4KLiveArena arena;ArmSmmu4KLiveState state{};
        ArmSmmu4KLiveVisibility visibility;
        uint64_t va=(upper?UINT64_MAX-(UINT64_C(1)<<bits)+1:0)+0x1ff000;
        CHECK(NativeAdrenoPrepareSmmuMemory(&pages,bits,40,va,8192,upper,16,&arena,&state,&visibility)==kIOReturnSuccess);
        CHECK(pages.pageCount()==1 && arena.config.table_physical==pages.pagePhysical(0) && arena.pages==pages.provider());
        CHECK(state.prepared && !state.poisoned && state.tables.table_pages==1);
        const volatile uint64_t *root=pages.pageMapping(0);
        for(unsigned i=0;i<512;++i)CHECK(!root[i]);
        ArmSmmu4KLiveResult audit;
        CHECK(ArmSmmu4KLiveAudit(&arena,&state,nullptr,0,&audit)==ArmSmmu4KSuccess);
        volatile uint64_t *writable=const_cast<volatile uint64_t *>(root);
        CHECK(!visibility.publish_table_page(visibility.cookie,writable,4096));
        CHECK(visibility.publish_table_page(visibility.cookie,writable,8192));
        CHECK(visibility.publish_table_page(visibility.cookie,writable+1,4096));
        uint64_t foreign[1024] __attribute__((aligned(4096)));
        CHECK(visibility.publish_table_page(visibility.cookie,reinterpret_cast<volatile uint64_t *>(foreign),4096));
        /* The provider's own lookups: a page it gave, nothing else. */
        CHECK(arena.pages->find(arena.pages->cookie,pages.pagePhysical(0))==root);
        CHECK(!arena.pages->find(arena.pages->cookie,pages.pagePhysical(0)+4096));
        CHECK(arena.pages->overlaps(arena.pages->cookie,pages.pagePhysical(0)-4096,4097));
        CHECK(!arena.pages->overlaps(arena.pages->cookie,pages.pagePhysical(0)-4096,4096));
        CHECK(pages.release()==kIOReturnSuccess && fixture.live.empty() && fixture.metadata.empty());++profiles;
    }
    unsigned refusals=0;
    for(unsigned failure=0;failure<4;++failure) {
        fixture=MemoryFixture{};
        NativeAdrenoTablePages pages;ArmSmmu4KLiveArena arena;ArmSmmu4KLiveState state{};
        ArmSmmu4KLiveVisibility visibility;
        if(failure==0)fixture.allocation_fail=true;
        if(failure==1)fixture.null_mapping=true;
        if(failure==2)fixture.cache_fail_call=1;
        if(failure==3)pages.quarantine();
        IOReturn expected=failure==0 || failure==1?kIOReturnNoMemory:failure==2?kIOReturnIOError:kIOReturnBusy;
        IOReturn got=NativeAdrenoPrepareSmmuMemory(&pages,48,40,0xffff0000001ff000,8192,1,16,&arena,&state,&visibility);
        CHECK(got==expected);
        CHECK(!visibility.publish_table_page && state.poisoned==(failure==2));
        CHECK(pages.release()==(failure==3?kIOReturnBusy:kIOReturnSuccess) && fixture.live.empty() && fixture.metadata.empty());++refusals;
    }
    /* 16 KiB host slab sub-allocator: 4x 4 KiB SMMU table pages per 16 KiB CPU page. */
    {
        fixture=MemoryFixture{};
        fixture.cpu_page_bytes=16384;
        NativeAdrenoTablePages pages;
        CHECK(pages.begin(40,32768)==kIOReturnSuccess);
        const ArmSmmu4KTablePages *prov=pages.provider();
        CHECK(prov);
        uint64_t phys[5]{};
        volatile uint64_t *maps[5]{};
        for(unsigned k=0;k<5;++k) {
            CHECK(prov->allocate(prov->cookie,&phys[k],&maps[k])==0);
            CHECK(phys[k] && !(phys[k]&4095) && maps[k] && !((uintptr_t)maps[k]&4095));
            for(unsigned w=0;w<512;++w)CHECK(!maps[k][w]);
            CHECK(pages.contains(maps[k]));
            CHECK(prov->find(prov->cookie,phys[k])==maps[k]);
        }
        /* Slots 0..3 share slab 0 (16 KiB); slot 4 allocates slab 1 (total 32 KiB, not 80 KiB). */
        CHECK(pages.pageCount()==5);
        CHECK(pages.backingBytes()==32768);
        CHECK(fixture.live.size()==2);
        CHECK(phys[1]==phys[0]+4096 && phys[2]==phys[0]+8192 && phys[3]==phys[0]+12288);
        CHECK(phys[4]>=phys[0]+16384);
        /* Overlap checks: entire slab [slab0, slab0+16384) is reserved; byte right after slab0 is NOT. */
        CHECK(!pages.overlaps(phys[0]-4096,4096));
        CHECK(pages.overlaps(phys[0]-4096,4097));
        CHECK(pages.overlaps(phys[0]+12288,4096));
        CHECK(!pages.overlaps(phys[0]+16384,4096));
        /* Unallocated slot 1 of slab 1 is covered by overlaps() but NOT returned by find(). */
        CHECK(!prov->find(prov->cookie,phys[4]+4096));
        CHECK(pages.overlaps(phys[4]+4096,4096));
        CHECK(!pages.overlaps(phys[4]+16384,4096));
        /* Visibility publisher accepts every slot (including slab-owned slots 1..3 with descriptor==nullptr). */
        ArmSmmu4KLiveVisibility vis{};
        CHECK(NativeAdrenoBindSmmuVisibility(&pages,&vis)==kIOReturnSuccess);
        for(unsigned k=0;k<5;++k)CHECK(!vis.publish_table_page(vis.cookie,maps[k],4096));
        /* Budget enforcement: 3 remaining slots in slab 1 fit within 32 KiB budget; 9th page requires slab 2 and fails. */
        for(unsigned k=0;k<3;++k) {
            uint64_t p=0;volatile uint64_t *m=nullptr;
            CHECK(prov->allocate(prov->cookie,&p,&m)==0);
        }
        CHECK(pages.pageCount()==8 && pages.backingBytes()==32768 && fixture.live.size()==2);
        {
            uint64_t p=0;volatile uint64_t *m=nullptr;
            CHECK(prov->allocate(prov->cookie,&p,&m)!=0);
        }
        CHECK(pages.release()==kIOReturnSuccess && pages.backingBytes()==0 && fixture.live.empty() && fixture.metadata.empty());
        /* Verify partial-release quarantine: if slab 0's complete() fails, pages stays quarantined with both slabs accounted. */
        fixture=MemoryFixture{};
        fixture.cpu_page_bytes=16384;
        NativeAdrenoTablePages qpages;
        CHECK(qpages.begin(40)==kIOReturnSuccess);
        const ArmSmmu4KTablePages *qprov=qpages.provider();
        for(unsigned k=0;k<5;++k) {
            uint64_t p=0;volatile uint64_t *m=nullptr;
            CHECK(qprov->allocate(qprov->cookie,&p,&m)==0);
        }
        CHECK(qpages.pageCount()==5 && qpages.backingBytes()==32768 && fixture.live.size()==2);
        fixture.complete_fail=true;
        CHECK(qpages.release()==kIOReturnIOError && qpages.quarantined() && qpages.backingBytes()==32768);
        CHECK(qpages.release()==kIOReturnBusy);
    }
    std::printf("PASS: %u on-demand table-page bindings, %u refusals, and 16 KiB 4x4K slab sub-allocator verified\n",profiles,refusals);
}
/* Physical-page maintenance (imported BOs): record it; no host page is touched. */
/* Host double: the page attribute change of user BOs has no host equivalent (no host page is touched). */
IOReturn NativeAdrenoSetPagesCacheMode(const NativeAdrenoPhysicalSpan *spans,size_t count,bool){return spans && count?kIOReturnSuccess:kIOReturnBadArgument;}
IOReturn NativeAdrenoReassertWriteCombined(const NativeAdrenoPhysicalSpan *spans,size_t count,uint32_t *reset)
{return spans && count && reset?kIOReturnSuccess:kIOReturnBadArgument;}
IOReturn NativeAdrenoMaintainPhysicalPages(uint64_t physical,size_t bytes,NativeAdrenoCacheOperation op)
{
    if(!physical || !bytes || ((physical|bytes)&4095) || op>NativeAdrenoInvalidate)std::abort();
    ++fixture.physical_calls;fixture.physical_bytes+=bytes;return kIOReturnSuccess;
}
