import importlib.util
import os
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("dev", Path(__file__).resolve().parents[1] / "dev.py")
dev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dev)

class DevKitTest(unittest.TestCase):
    def test_workspace_is_scoped_by_project(self):
        with tempfile.TemporaryDirectory() as root:
            env = dict(dev.DEFAULTS, DEV_WORKSPACE=root, DEV_PROJECT="sample")
            path = dev.workspace(env)
            self.assertEqual(path, Path(root) / "projects-data" / "sample")
            for directory in dev.DIRS:
                self.assertTrue((path / directory).is_dir())
            self.assertEqual(dev.workspace(env), path)

    def test_config_overrides_and_port_validation(self):
        with tempfile.TemporaryDirectory() as root, patch.object(dev, "ROOT", Path(root)), patch.dict(os.environ, {}, clear=True):
            (Path(root) / ".env.local").write_text("APP_PORT=8085\n", encoding="utf-8")
            self.assertEqual(dev.config()["APP_PORT"], "8085")
            os.environ["APP_PORT"] = "8086"
            self.assertEqual(dev.config()["APP_PORT"], "8086")
            os.environ["APP_PORT"] = "5432"
            with self.assertRaises(ValueError):
                dev.config()

    def test_invalid_project_rejected(self):
        with tempfile.TemporaryDirectory() as root, patch.object(dev, "ROOT", Path(root)), patch.dict(os.environ, {"DEV_PROJECT": "../other"}, clear=True):
            with self.assertRaises(ValueError):
                dev.config()


class NativeKitTest(unittest.TestCase):
    def test_native_default_and_remote_rejected_without_parameters(self):
        with tempfile.TemporaryDirectory() as root, patch.object(dev, 'ROOT', Path(root)), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(dev.config()['INFRA_MODE'], 'native')
            os.environ['INFRA_MODE'] = 'remote'
            with self.assertRaises(ValueError): dev.config()

    def test_remote_never_calls_local_services(self):
        with patch.object(dev, 'compose') as docker, patch.object(dev.native, 'down') as native:
            dev.infra_down({'INFRA_MODE':'remote'})
            docker.assert_not_called(); native.assert_not_called()
            with self.assertRaises(RuntimeError): dev.local_only({'INFRA_MODE':'remote'})
            with self.assertRaises(RuntimeError): dev.verify({'INFRA_MODE':'remote'})

    def test_native_dispatch_does_not_call_docker(self):
        with tempfile.TemporaryDirectory() as root, patch.object(dev.native, 'up') as up, patch.object(dev, 'compose') as docker:
            env = dict(dev.DEFAULTS, DEV_WORKSPACE=root)
            dev.infra_up(env)
            up.assert_called_once_with(env); docker.assert_not_called()

    def test_rejects_bad_checksum_and_zip_traversal(self):
        import zipfile
        with tempfile.TemporaryDirectory() as root:
            path = Path(root); archive = path / 'test.zip'; dest = path / 'out'; dest.mkdir()
            with zipfile.ZipFile(archive,'w') as z: z.writestr('../evil.txt','no')
            with self.assertRaises(ValueError): dev.native.safe_extract(archive, dest)
            with self.assertRaises(ValueError): dev.native.install_archive(archive, path/'install', '0'*64,'sha256','postgres')
            self.assertFalse((path/'evil.txt').exists())

    def test_import_verified_archive_and_reject_overwrite(self):
        import zipfile
        with tempfile.TemporaryDirectory() as root:
            path = Path(root); archive = path/'pg.zip'; dest = path/'tools/pg'
            exe = 'pg_ctl.exe' if os.name == 'nt' else 'pg_ctl'
            with zipfile.ZipFile(archive,'w') as z: z.writestr('pgsql/bin/'+exe,'fixture')
            sha = dev.native.digest(archive,'sha256')
            dev.native.install_archive(archive, dest, sha, 'sha256','postgres')
            self.assertTrue((dest/'bin'/exe).is_file())
            with self.assertRaises(RuntimeError): dev.native.install_archive(archive, dest, sha, 'sha256','postgres')

    def test_native_reset_quarantines_data_and_keeps_backups(self):
        with tempfile.TemporaryDirectory() as root, patch.object(dev.native, 'down_unlocked'):
            env = dict(dev.DEFAULTS, DEV_WORKSPACE=root)
            proj = dev.workspace(env)
            data = proj/'bdd/data'; data.mkdir(); (data/'PG_VERSION').write_text('17')
            (proj/'bdd/backups/a.dump').write_text('fixture')
            dev.native.reset(env)
            self.assertFalse(data.exists())
            self.assertTrue((proj/'bdd/backups/a.dump').exists())
            self.assertEqual(len(list((proj/'tmp').glob('reset-*/postgresql/PG_VERSION'))),1)

    def test_verify_uses_dedicated_ports(self):
        with tempfile.TemporaryDirectory() as root, patch.object(dev, 'infra_up') as up, patch.object(dev, 'infra_down') as down, patch.object(dev, 'execute') as execute:
            env = dict(dev.DEFAULTS, DEV_WORKSPACE=root)
            dev.verify(env)
            actual = up.call_args.args[0]
            self.assertEqual(actual['DEV_PROJECT'], env['DEV_PROJECT']+'-it')
            self.assertEqual(actual['POSTGRES_PORT'], env['IT_POSTGRES_PORT'])
            self.assertEqual(actual['DEVKIT_IT_ENABLED'], 'true')
            down.assert_called_once_with(actual)
            execute.assert_called_once_with(actual,'mvn','-B','verify')

if __name__ == "__main__": unittest.main()
