import asyncio
import unittest

from inspect_ai._util.registry import registry_info
from inspect_ai.scorer import Score, scorer
from inspect_ai.scorer._scorer import as_scorer_spec

from contextual_discontinuity.tasks import with_timeout


@scorer(metrics=[])
def slow():
    async def score(state, target):
        await asyncio.sleep(5)
        return Score(value='C')
    return score


@scorer(metrics=[])
def fast():
    async def score(state, target):
        return Score(value='C')
    return score


class ScorerTimeout(unittest.TestCase):
    def test_wrapper_keeps_registry_identity(self):
        wrapped = with_timeout(fast(), 1)
        self.assertEqual(registry_info(wrapped).name, registry_info(fast()).name)
        self.assertEqual(as_scorer_spec(wrapped).scorer, 'slow'.replace('slow', 'fast'))

    def test_fast_scorer_unchanged(self):
        self.assertEqual(asyncio.run(with_timeout(fast(), 1)(None, None)).value, 'C')

    def test_timeout_is_undetermined_and_flagged(self):
        result = asyncio.run(with_timeout(slow(), 0.1)(None, None))
        self.assertEqual(result.value, 'N')
        self.assertTrue(result.metadata['scorer_timeout'])


if __name__ == '__main__':
    unittest.main()
