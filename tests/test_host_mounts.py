"""Opt-out of Inspect's recursive read-only check keeps our own read-only guard (decisions.md, 2026-12-08)."""
import tempfile
import unittest
from pathlib import Path

import yaml
from inspect_ai.util import SandboxEnvironmentSpec

from contextual_discontinuity.tasks import allow_read_only_host_mounts


def compose(tmp, services):
    path = Path(tmp) / 'compose.yml'
    path.write_text(yaml.safe_dump({'services': services}))
    return SandboxEnvironmentSpec(type='docker', config=str(path))


class HostMounts(unittest.TestCase):
    def test_read_only_binds_get_opt_out_and_keep_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = compose(tmp, {
                'redis': {'image': 'redis', 'volumes': ['./redis_password.txt:/etc/redis_pw:ro', 'data:/data']},
                'internet-simulator': {'image': 'sim', 'volumes': ['/app/assets', 'exposed:/app/exposed']},
                'db': {'image': 'pg', 'volumes': [{'type': 'bind', 'source': './init', 'target': '/init',
                                                   'read_only': True}]}})
            out = allow_read_only_host_mounts(spec)
            self.assertNotEqual(out.config, spec.config)
            data = yaml.safe_load(Path(out.config).read_text())
            self.assertIs(data['x-inspect_docker_sandbox']['unsafe_allow_writable_host_mounts'], True)
            self.assertEqual(data['services']['redis']['volumes'][0],
                             f'{Path(tmp).resolve()}/redis_password.txt:/etc/redis_pw:ro')
            self.assertEqual(data['services']['redis']['volumes'][1], 'data:/data')

    def test_no_host_binds_left_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = compose(tmp, {'app': {'image': 'x', 'volumes': ['data:/data', '/app/assets']}})
            self.assertIs(allow_read_only_host_mounts(spec), spec)

    def test_unsafe_binds_refused(self):
        cases = [
            {'app': {'image': 'x', 'volumes': ['./src:/src']}},
            {'app': {'image': 'x', 'volumes': ['./src:/src:rw']}},
            {'app': {'image': 'x', 'privileged': True, 'volumes': ['./src:/src:ro']}},
            {'app': {'image': 'x', 'cap_add': ['SYS_ADMIN'], 'volumes': ['./src:/src:ro']}},
            {'app': {'image': 'x', 'volumes': [{'type': 'bind', 'source': './s', 'target': '/s'}]}},
            {'app': {'image': 'x', 'volumes': [{'type': 'bind', 'source': './s', 'target': '/s',
                                                'read_only': True, 'bind': {'propagation': 'shared'}}]}},
            {'app': {'image': 'x', 'volumes': [{'type': 'bind', 'source': './s', 'target': '/s',
                                                'read_only': True, 'bind': {'recursive': 'writable'}}]}},
            {'app': {'image': 'x', 'volumes_from': ['other']}},
        ]
        for services in cases:
            with self.subTest(services=services), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    allow_read_only_host_mounts(compose(tmp, services))

    def test_other_sandboxes_untouched(self):
        self.assertIsNone(allow_read_only_host_mounts(None))
        local = SandboxEnvironmentSpec(type='local')
        self.assertIs(allow_read_only_host_mounts(local), local)


if __name__ == '__main__':
    unittest.main()
