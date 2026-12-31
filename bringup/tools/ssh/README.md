# SSH 接管说明（仅公钥，无私钥）

## 已安装的访问方式（7035k 起）

- 设备用户：`uke`，本地密码（2026-12-31 时）：`uke1234`
- 主机：`192.168.0.76`（DHCP，可能变化；用 `tools/remote-ops/scan22b.py` 扫描局域网）
- 公钥（已写入镜像 addon 的 `Library/Application Support/UniXNU/AutoLogin/authorized_keys`，`org.unixnu.remote-access` 启动时复制到 `/Users/uke/.ssh/authorized_keys`）：

  ```
  ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHg8ix8HS4KsT203RrHLJpj0R/rXTnMYVAg6Ls2yNi3j uke-macos-bringup
  ```

  指纹：`SHA256:xCkRAMUnxElpypIm789zUR5aOompwYKy/upIa6zk+EE`

- 私钥 **不在公开仓库**。旧主机路径：`D:\mipad\tools\ssh\uke_ed25519`（权限 600）。请通过离线/加密方式拷走，不要通过公开仓库或 Release 传播；若私钥曾泄露，请立即更换：在新公钥追加到 `~/.ssh/authorized_keys` 后删除旧公钥，并修改 `uke` 密码。
- 登录命令（旧主机）：

  ```powershell
  ssh -i D:\mipad\tools\ssh\uke_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL uke@192.168.0.76
  ```

  ```sh
  ssh -i ~/.ssh/uke_ed25519 -o IdentitiesOnly=yes uke@192.168.0.76
  ```

- 密码登录：`/etc/ssh/sshd_config` 已设 `PasswordAuthentication yes`，但 2026-12-31 设备低电离线前**未用密码成功登录验证**（当时用公钥成功）。如公钥不可用，可试 `ssh uke@192.168.0.76` 输入 `uke1234`。
- `sudo` 密码同样是 `uke1234`；远程脚本写法：`echo uke1234 | sudo -S -p '' <cmd>`。

## 替换/追加公钥

已有 SSH 访问时：

```sh
# 在接手主机上生成新密钥
ssh-keygen -t ed25519 -f ~/.ssh/uke_new -C "new-handoff-host"
# 追加到平板（会提示输入 uke 的密码或使用旧私钥）
cat ~/.ssh/uke_new.pub | ssh -i <old-key> uke@192.168.0.76 'mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys'
```

如果当前没有可用 SSH：在设备桌面打开「终端」（若可）执行同样命令；或需重刷带公钥的镜像（7035k 及之后版本都只含上面那一把公钥，不包含新密钥）。

## 为什么不能依赖 GUI 密码框

- `coreauthd` 报 `ACMContextCreateWithFlags rc=-5`，缺 SEP/ACM 用户态（`uke-sep-tool` / `com.uke.sep-sync`），所以系统设置/隐私授权里的密码弹窗输入 `uke1234` 也可能失败。
- `SecureToken` 标签（`;DisabledTags;SecureToken`）已追加到 `uke` 的 AuthenticationAuthority，但 `opendirectoryd` 仍报 `not a SecureToken user`，不是真正的 SecureToken。
- 结论：管理员操作一律走 SSH + `sudo`；不要通过 GUI 密码框做权限变更。

## 安全提醒

- 仓库 `kings0527/uke-macos-build`、`kings0527/macos-foruke` 均为 **PUBLIC**；`docs/WORKLOG-2026-12-25.md` 等历史记录已包含设备密码 `uke1234` 与局域网 IP。交接后建议尽快改密（`passwd`）并更换 SSH 密钥；改密后需同步更新 `autologin-fix` 脚本/交接文档中的密码引用（如 `unlock.sh` 不依赖密码则无需改）。
- 设备当前 `sshd` 常驻并把 `authorized_keys` 放在 Data；若重置 Data（`data-reset=1`）或重刷 87 GiB seed，SSH/Wi-Fi/Safari 等 Data 修复都会丢失，需要重新应用或从 7035k+ 镜像的启动脚本恢复。
- 不要在公开 Issue/日志里贴新的私钥或改后的密码。
