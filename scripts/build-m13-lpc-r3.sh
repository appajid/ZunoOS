#!/bin/bash
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64;src=$sdk/src-m13-lpc-r3;d=build/m13-lpc-r3-amd64
[ ! -e "$src" ];mkdir "$src" "$d"
cp "$sdk/zuno-kernel734/drivers/mfd/lpc_ich.c" "$src/"
python3 - "$src/lpc_ich.c" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();at=s.index('#include');s=s[:at]+'#include <linux/dmi.h>\n#include <linux/io.h>\n'+s[at:]
needle='struct lpc_ich_priv {\n';assert needle in s;s=s.replace(needle,needle+'\tu32 qemu_pmbase;\n\tu8 qemu_pmctrl;\n\tu16 qemu_sci_enable;\n\tbool qemu_pm_saved;\n')
pos=s.index('static struct pci_driver lpc_ich_driver = {')
s=s[:pos]+'''/* Q35 resets vendor-specific PM decode registers across virtual S3.
 * Restore them before ACPI resume touches the PM I/O range. Real hardware
 * is deliberately excluded from this engineering-profile quirk.
 */
static int lpc_ich_qemu_suspend_noirq(struct device *device)
{
 struct pci_dev *dev = to_pci_dev(device);
 struct lpc_ich_priv *priv = pci_get_drvdata(dev);

 if (dev->device != 0x2918 || !dmi_match(DMI_SYS_VENDOR, "QEMU"))
  return 0;
 if (pci_read_config_dword(dev, 0x40, &priv->qemu_pmbase) ||
     pci_read_config_byte(dev, 0x44, &priv->qemu_pmctrl))
  return -EIO;
 if (!(priv->qemu_pmctrl & 0x80) || !(priv->qemu_pmbase & 0xff80))
  return -EINVAL;
 priv->qemu_sci_enable = inw((priv->qemu_pmbase & 0xff80) + 4) & 1;
 priv->qemu_pm_saved = true;
 return 0;
}

static int lpc_ich_qemu_resume_noirq(struct device *device)
{
 struct pci_dev *dev = to_pci_dev(device);
 struct lpc_ich_priv *priv = pci_get_drvdata(dev);

 if (!priv->qemu_pm_saved)
  return 0;
 if (pci_write_config_byte(dev, 0x44, 0) ||
     pci_write_config_dword(dev, 0x40, priv->qemu_pmbase) ||
     pci_write_config_byte(dev, 0x44, priv->qemu_pmctrl))
  return -EIO;
 /* Preserve SCI enable, but never replay the sleep-enable trigger. */
 outw((inw((priv->qemu_pmbase & 0xff80) + 4) & ~(1 | 0x2000)) |
      priv->qemu_sci_enable, (priv->qemu_pmbase & 0xff80) + 4);
 priv->qemu_pm_saved = false;
 return 0;
}

static const struct dev_pm_ops lpc_ich_qemu_pm_ops = {
 .suspend_noirq = lpc_ich_qemu_suspend_noirq,
 .resume_noirq = lpc_ich_qemu_resume_noirq,
};

'''+s[pos:]
s=s.replace('.name\t\t= "lpc_ich",','.name\t\t= "lpc_ich",\n\t.driver.pm\t= &lpc_ich_qemu_pm_ops,');assert '.driver.pm' in s;p.write_text(s)
PY
printf 'obj-m := lpc_ich.o\n' > "$src/Makefile"
chroot "$sdk" make -C /zuno-kernel734 O=/kernel734-out-amd64 ARCH=x86 LLVM=-19 M=/src-m13-lpc-r3 -j2 modules
chroot "$sdk" llvm-strip-19 --strip-debug /src-m13-lpc-r3/lpc_ich.ko
chroot "$sdk" llvm-objcopy-19 --dump-section .note.gnu.build-id=/src-m13-lpc-r3/lpc-build-id /src-m13-lpc-r3/lpc_ich.ko
chroot "$sdk" /kernel734-out-amd64/scripts/sign-file sha256 /kernel734-out-amd64/certs/signing_key.pem /kernel734-out-amd64/certs/signing_key.x509 /src-m13-lpc-r3/lpc_ich.ko
cp "$src/lpc_ich.ko" "$src/lpc-build-id" "$src/lpc_ich.c" "$src/Makefile" "$d/"
diff -u --label a/drivers/mfd/lpc_ich.c --label b/drivers/mfd/lpc_ich.c "$sdk/zuno-kernel734/drivers/mfd/lpc_ich.c" "$src/lpc_ich.c" > "$d/lpc-qemu-s3.patch" || [ "$?" = 1 ]
modinfo "$d/lpc_ich.ko" > "$d/modinfo.txt"
sha256sum "$d/"* > "$d/SHA256SUMS"
echo M13_LPC_QEMU_PM_MODULE_BUILT
