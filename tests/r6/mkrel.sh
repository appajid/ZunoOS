set -e
cd "$ZUNO_LAB"; a=$1; mkdir -p rel/$a
R=root/$a
if [ ! -e $R/.qa ]; then
 for f in ca crl leaf keyring; do cat keys/good/$f.pem > $R/usr/lib/zunoos/trust/update/$f.pem; done
 install -m755 tools/$a/zuno-trust $R/usr/lib/zunoos/zuno-trust
fi
for v in ${2:-1.3.20 1.3.21 1.3.22 1.3.23}; do
 [ -e rel/$a/$v.raucb ] && continue
 [ -e rel/$a/$v.sqfs ] || bash src/scripts/r6/build-root.sh $a $R tools/$a rel/$a/$v.sqfs $v
 c=rel/$a/c-$v; mkdir -p $c; ln -f rel/$a/$v.sqfs $c/rootfs.squashfs
 printf '[update]\ncompatible=zunoos-managed-alpha-%s-update\nversion=%s\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n' $a $v > $c/manifest.raucm
 rauc bundle --cert=keys/good/leaf.pem --key=keys/good/leaf.key $c rel/$a/$v.raucb 2>&1 | tail -1
done
