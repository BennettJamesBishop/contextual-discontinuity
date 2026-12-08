"""Cache only the exact validation image digests; refuse conflicting local tags."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def seed(env, *, pull=False):
    pins = json.loads((ROOT / 'configs/model-registry-validation-images.json').read_text())
    def inspect(ref):
        result = subprocess.run(['docker', 'image', 'inspect', ref], env=env, capture_output=True, text=True)
        return json.loads(result.stdout)[0] if result.returncode == 0 else None
    for tag, ref in pins['images'].items():
        image = inspect(ref)
        if image is None and pull:
            subprocess.run(['docker', 'pull', ref], env=env, check=True)
            image = inspect(ref)
        if image is None:
            raise RuntimeError(f'Missing pinned image {ref}; run scripts/seed_validation_images.py')
        assert ref in image['RepoDigests'], ref
        existing = inspect(tag)
        if existing and existing['Id'] != image['Id']:
            raise RuntimeError(f'Refusing to replace conflicting cached tag {tag}')
        if not existing:
            subprocess.run(['docker', 'tag', ref, tag], env=env, check=True)
    print('Verified exact validation image digests and local tag mappings.', flush=True)


if __name__ == '__main__':
    from free_smoke import free_environment
    seed(free_environment(), pull=True)
