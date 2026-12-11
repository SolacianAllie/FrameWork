import json
import shutil
import subprocess
import unittest
from unittest.mock import AsyncMock

from framework.steam_audio import SteamAudio, channels


class SteamAudioTests(unittest.IsolatedAsyncioTestCase):
    async def test_current_channels_and_legacy_detection(self):
        evaluate = AsyncMock(return_value=None)
        audio = SteamAudio(evaluate)
        self.assertIsNone(await audio.status())
        evaluate.return_value = {
            'main': {'available': True, 'muted': False, 'volume': 0.71},
            'mirror': {'available': False, 'muted': False, 'volume': 0},
            'microphone': {'available': True, 'muted': True, 'volume': 1},
        }
        result = await audio.status()
        self.assertEqual(result['main']['volume'], 71)
        self.assertTrue(result['microphone']['muted'])
        self.assertFalse(result['mirror']['available'])
        evaluate.side_effect = ConnectionError('Steam restarted')
        result = await audio.status()
        self.assertFalse(result['main']['available'], 'a transient failure cannot select a different legacy sink')

    async def test_writes_are_validated_and_only_missing_legacy_store_falls_back(self):
        audio = SteamAudio(AsyncMock(return_value=None))
        self.assertFalse(await audio.change('main', volume=40))
        self.assertFalse(await audio.change('microphone', muted=True))
        for change in (
            {'volume': True},
            {'volume': float('nan')},
            {'volume': 101},
            {'muted': 1},
            {'volume': 50, 'muted': False},
        ):
            with self.assertRaises(ValueError):
                await audio.change('main', **change)
        with self.assertRaises(ValueError):
            await audio.change('unknown', volume=30)
        audio.evaluate.return_value = True
        self.assertTrue(await audio.change('mirror', volume=35))
        audio.evaluate.return_value = None
        with self.assertRaises(ValueError):
            await audio.change('main', muted=True)

    @unittest.skipUnless(shutil.which('node'), 'requires Node for the Steam store fixture')
    async def test_each_channel_calls_its_own_steam_method_and_preserves_other_fields(self):
        for name, method in [
            ('main', 'SetMainVolumeSettings'),
            ('mirror', 'SetAudioMirrorVolumeSettings'),
            ('microphone', 'SetMicrophoneVolumeSettings'),
        ]:
            evaluate = AsyncMock(return_value=True)
            audio = SteamAudio(evaluate)
            await audio.change(name, volume=42)
            expression = evaluate.call_args.args[0]
            script = '''const fs=require('fs'),vm=require('vm');const expression=JSON.parse(fs.readFileSync(0,'utf8'));
 const calls=[],store={m_MainVolume:{available:true,muted:true,volume:.1,tag:'main'},
 m_AudioMirrorVolume:{available:true,muted:false,volume:.2,tag:'mirror'},m_MicrophoneVolume:{available:true,muted:true,volume:.3,tag:'microphone'}};
 for(const key of ['SetMainVolumeSettings','SetAudioMirrorVolumeSettings','SetMicrophoneVolumeSettings'])store[key]=value=>calls.push([key,value]);
 const result=vm.runInNewContext(expression,{window:{vrAudioSettingsStore:store}});process.stdout.write(JSON.stringify({calls,result}));'''
            result = subprocess.run(
                ['node', '-e', script], input=json.dumps(expression), text=True, capture_output=True, check=True
            )
            answer = json.loads(result.stdout)
            self.assertTrue(answer['result'])
            self.assertEqual(
                answer['calls'], [[method, {'available': True, 'muted': False, 'volume': 0.42, 'tag': name}]]
            )

    def test_invalid_channel_data_never_becomes_a_slider(self):
        for value in (float('nan'), float('inf'), -1, 2, True, '0.5'):
            self.assertFalse(
                channels({'main': {'available': True, 'muted': False, 'volume': value}})['main']['available']
            )


if __name__ == '__main__':
    unittest.main()
