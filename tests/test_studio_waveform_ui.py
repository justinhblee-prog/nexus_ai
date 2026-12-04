from pathlib import Path
import unittest

from studio_project import ProjectValidationError, validate_project_document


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

    def project_with_waveform(self, peaks):
        return {
            "schema_version": 1,
            "project_id": "waveform-project",
            "revision": 1,
            "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
            "duration_ms": 10000,
            "language_variants": ["ko"],
            "tracks": [{
                "id": "audio-track",
                "kind": "audio",
                "order": 0,
                "clips": [{
                    "id": "audio-clip",
                    "asset_id": "asset-audio",
                    "source_in_ms": 0,
                    "source_out_ms": 1000,
                    "timeline_start_ms": 0,
                    "rate": 1,
                    "waveform_peaks": peaks,
                }],
            }],
        }

    def test_project_contract_preserves_bounded_waveform_peaks(self):
        peaks = [0.0, 0.25, 0.5, 1.0]
        result = validate_project_document(self.project_with_waveform(peaks))
        self.assertEqual(result["tracks"][0]["clips"][0]["waveform_peaks"], peaks)

    def test_project_contract_rejects_oversized_or_invalid_waveform_peaks(self):
        invalid = (
            ([0.1] * 129, "clip_waveform_peaks_must_be_array_within_limit"),
            ([-0.1], "clip_waveform_peak_out_of_range"),
            ([1.1], "clip_waveform_peak_out_of_range"),
            ([True], "clip_waveform_peak_out_of_range"),
            ([float("nan")], "clip_waveform_peak_out_of_range"),
        )
        for peaks, error in invalid:
            with self.subTest(peaks=str(peaks)[:20]), self.assertRaisesRegex(ProjectValidationError, error):
                validate_project_document(self.project_with_waveform(peaks))

    def test_timeline_draws_saved_audio_waveforms_without_changing_clip_timing(self):
        self.assertIn('class="studio-waveform"', self.workspace)
        self.assertIn('class="studio-track-clip-label"', self.workspace)
        self.assertIn("viewBox=\"0 0 100 24\"", self.workspace)
        self.assertIn("item.start/duration*100", self.workspace)
        self.assertIn("item.end-item.start", self.workspace)


if __name__ == "__main__":
    unittest.main()
