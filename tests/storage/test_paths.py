import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from storage_paths import require_regular_image
class StorageBoundary(unittest.TestCase):
 def test_canonical_alias_and_rejections(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);external=root/'external';external.mkdir();allowed=root/'m9-arm64';allowed.symlink_to(external,target_is_directory=True)
   image=external/'good.img';image.write_bytes(b'fixture')
   self.assertEqual(require_regular_image(allowed/'good.img',allowed),image.resolve())
   sibling=root/'m9-arm64-other';sibling.mkdir();outside=sibling/'outside.img';outside.write_bytes(b'outside')
   with self.assertRaises(ValueError):require_regular_image(outside,allowed)
   (external/'escape.img').symlink_to(outside)
   with self.assertRaises(ValueError):require_regular_image(external/'escape.img',allowed)
   with self.assertRaises(ValueError):require_regular_image(external,allowed)
   with self.assertRaises(FileNotFoundError):require_regular_image(root/'missing.img',allowed)
if __name__=='__main__':unittest.main()
