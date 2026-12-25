# 02 — Jailbreak and Linux (PS4-Multiboot)

This is the route used for the test console (PS4 Pro, firmware 12.02, Belize B0). Exploit and
loader support changes quickly: **always follow the current official documentation** of each
project, and check that your exact firmware and southbridge are listed before you start.

## Chain used

1. **Entry / kernel exploit:** [Vue-after-free 2.0](https://github.com/Vuemony/vue-after-free)
   (supports firmware 12.02 at the time of testing).
2. **Homebrew enabler:** [GoldHEN](https://github.com/GoldHEN/GoldHEN). Provides the payload
   loader (BinLoader), FTP server (port 2121) and System Information (southbridge readout).
3. **Linux:** [PS4-Multiboot](https://github.com/blue0x1/PS4-Multiboot) **v1.5.0-beta.10**, normal
   Linux payload, Ubuntu rootfs installed as an **internal 100 GB image**.

## Before you start

- **Back up** saves and data, and verify the backup. Know the erase scope of each step: some
  jailbreak/restore routes wipe the console; a USB Linux install erases the whole target USB; an
  internal Multiboot install creates a fixed-size image file in free space and does not format
  the PS4 disk.
- Use Ethernet. Have a USB keyboard for first boot.
- Download every artifact from the official release pages and verify `SHA256SUMS`
  (`sha256sum -c SHA256SUMS`).

## Install outline (Multiboot v1.5.0-beta.10)

1. Jailbreak with Vue-after-free, load GoldHEN, read the southbridge in GoldHEN → Settings →
   System → System Information.
2. Enable GoldHEN FTP (port 2121) and upload in **binary** mode, using the layout from the
   Multiboot README:

   | File | Destination |
   |---|---|
   | `bzImage`, `initramfs.cpio.gz`, `bootargs.txt` | `/data/linux/boot/` |
   | normal Linux payload | `/data/payloads/` |
   | `ubuntu-ps4-rootfs.tar.xz` | `/user/home/` |
   | `ps4-mesa.tar.xz` (optional desktop graphics) | `/user/home/` |

3. Run the normal Linux payload from GoldHEN's payload menu. Wait for the Multiboot menu, then
   choose **Install to PS4** and the image size (we used 100 GB; it can't be resized later).
   Disconnect all non-target USB storage first, and answer before the menu times out.
4. At first login, **change the default passwords immediately** (`passwd`, `sudo passwd root`).

## HDCP

Sequence HDCP per step instead of using one setting throughout. Vue-after-free required HDCP
**enabled** to launch on the test console. Linux display troubleshooting can require it
**disabled**. Enable it for the jailbreak and GoldHEN, then disable it and start Linux from
GoldHEN's payload menu, without reopening Vue.

## After installation

```bash
cat /etc/os-release; uname -r; nproc; free -h; df -h /
grep -owE 'avx2|avx|f16c|fma' /proc/cpuinfo | sort | uniq -c   # expect avx + f16c only
ls /opt/ps4-mesa                                                # Multiboot desktop Mesa
```

### Optional: SSH and a static address

```bash
sudo apt install -y openssh-server
# Use keys where possible. If you enable root/password login, keep it on a trusted LAN only.
```

A static address via netplan is reliable; apply it with an automatic rollback so a mistake does
not lock you out:

```bash
cp /etc/netplan/10-lxc.yaml /root/netplan.backup
cat > /etc/netplan/10-lxc.yaml <<'EOF'
network:
  version: 2
  ethernets:
    eth0:
      dhcp4: false
      addresses: [<PS4_IP>/24]
      routes: [{to: default, via: <GATEWAY_IP>}]
      nameservers: {addresses: [<DNS_IP>]}
EOF
chmod 600 /etc/netplan/10-lxc.yaml && netplan generate
systemd-run --unit=net-rollback --on-active=180 /bin/sh -c 'cp /root/netplan.backup /etc/netplan/10-lxc.yaml && netplan apply'
systemd-run --unit=net-apply --on-active=3 /usr/sbin/netplan apply
# reconnect on the new address within 3 minutes, then:
systemctl stop net-rollback.timer
```

Reserve the address in your DHCP server (or exclude it from the pool).

## Repeat boots

A full power-off needs the jailbreak again: Vue → GoldHEN → normal Linux payload → select
Ubuntu in the Multiboot menu. `poweroff` in Linux shuts the console down. The services below
start automatically.

## Not possible on this kernel

- **KVM / Proxmox / VMs:** `CONFIG_KVM` is disabled in the Multiboot kernel. Use containers.
- **ROCm / HIP:** `CONFIG_HSA_AMD` is unset and mainline KFD doesn't know the PS4 GPUs. Vulkan
  is the working compute path. (Scottcjn/ps4-rocm documents an experimental KFD patch.)
