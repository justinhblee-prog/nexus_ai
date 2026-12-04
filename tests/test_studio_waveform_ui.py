from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StudioWaveformUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_audio_waveform_extraction_is_bounded_and_optional(self):
        self.assertIn("async function extractStudioWaveformPeaks", self.workspace)
        self.assertIn("window.AudioContext||window.webkitAudioContext", self.workspace)
        self.assertIn("audio.duration>600", self.workspace)
        self.assertIn("file.size<=20*1024*1024", self.workspace)
        self.assertIn("return []", self.workspace)
        self.assertIn("await context.close()", self.workspace)

    def test_uploaded_and_generated_audio_store_waveform_peaks_in_project_clips(self):
        self.assertIn("waveform_peaks:waveformPeaks", self.workspace)
        self.assertIn("waveform_peaks:c.waveform_peaks", self.workspace)
        self.assertIn("extractStudioWaveformPeaks(bytes.slice(0))", self.workspace)
        self.assertIn("extractStudioWaveformPeaks(audioBytes.slice(0))", self.workspace)

    def test_timeline_draws_saved_audio_waveforms_without_changing_clip_timing(self):
        self.assertIn('class="studio-waveform"', self.workspace)
        self.assertIn('class="studio-track-clip-label"', self.workspace)
        self.assertIn("viewBox=\"0 0 100 24\"", self.workspace)
        self.assertIn("item.start/duration*100", self.workspace)
        self.assertIn("item.end-item.start", self.workspace)


if __name__ == "__main__":
    unittest.main()
