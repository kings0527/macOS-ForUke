# drivers/AdrenoMetal — sibling header only

`OriginalAcceleratorABI.h` is vendored verbatim from `UniXNU/AdrenoMetal` at commit
`a4f768f65f08cd7c1b1e33588a1d600774641049` (the AdrenoMetal pin in `feeds.toml`), sha256
`2eb54113be34c87f574d278716da09d00aac6211b7542b585510ef2a01d25c05` (1,022 B).
It is byte-identical to the header at the UniXNU submodule pin `5beb6b52`.

Why it lives here: `drivers/Adreno740/NativeAdrenoAccelerator.cpp` includes it as
`#include "../AdrenoMetal/OriginalAcceleratorABI.h"`. `drivers/Adreno740` is an in-tree directory of this
repository (feeds.toml `local = "drivers/Adreno740"`), so the compiler resolves `..` from the real directory
`device/drivers/Adreno740`, i.e. `device/drivers/AdrenoMetal/OriginalAcceleratorABI.h` — which a link to the
UniXNU checkout under `tree/drivers/AdrenoMetal` does not satisfy. `scripts/build-adreno740-accelerator.py` also
hashes the file at `source.resolve().parent.parent / "AdrenoMetal/OriginalAcceleratorABI.h"`.

