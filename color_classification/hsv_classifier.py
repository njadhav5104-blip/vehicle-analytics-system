"""CPU-compatible dominant vehicle colour estimator using OpenCV HSV analysis."""

import cv2
import numpy as np

from color_classification.base import BaseColorClassifier, ColorPrediction


class HsvColorClassifier(BaseColorClassifier):
    """Classifies vehicle paint colour from BGR crops via vectorized HSV masks."""

    def __init__(self, *, min_pixels: int = 16, resize_max_dim: int = 96) -> None:
        self._min_pixels = min_pixels
        self._resize_max_dim = resize_max_dim

    @property
    def classifier_name(self) -> str:
        return "opencv-hsv-cpu"

    def classify_crop(self, crop_bgr: np.ndarray) -> ColorPrediction:
        """Estimate dominant vehicle colour and confidence from a BGR crop."""
        if crop_bgr is None or crop_bgr.size == 0:
            return ColorPrediction(color="unknown", confidence=0.0, scores={})

        h, w = crop_bgr.shape[:2]
        if (h * w) < self._min_pixels:
            return ColorPrediction(color="unknown", confidence=0.0, scores={})

        if max(h, w) > self._resize_max_dim:
            scale = self._resize_max_dim / float(max(h, w))
            resized = cv2.resize(
                crop_bgr,
                (max(4, int(round(w * scale))), max(4, int(round(h * scale)))),
                interpolation=cv2.INTER_AREA,
            )
        else:
            resized = crop_bgr

        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        hue = hsv[..., 0]
        sat = hsv[..., 1]
        val = hsv[..., 2]

        # Ignore near-pure-black undercarriage/deep shadow unless almost everything is dark
        non_shadow = val >= 20
        if int(np.count_nonzero(non_shadow)) >= max(8, int(0.15 * val.size)):
            h_vec = hue[non_shadow]
            s_vec = sat[non_shadow]
            v_vec = val[non_shadow]
        else:
            h_vec = hue.reshape(-1)
            s_vec = sat.reshape(-1)
            v_vec = val.reshape(-1)

        total_pixels = int(v_vec.size)
        if total_pixels == 0:
            return ColorPrediction(color="unknown", confidence=0.0, scores={})

        achromatic = s_vec < 42
        chromatic = ~achromatic

        counts: dict[str, int] = {
            "white": int(np.count_nonzero(achromatic & (v_vec >= 195))),
            "silver": int(np.count_nonzero(achromatic & (v_vec >= 135) & (v_vec < 195))),
            "gray": int(np.count_nonzero(achromatic & (v_vec >= 55) & (v_vec < 135))),
            "black": int(np.count_nonzero(achromatic & (v_vec < 55))),
            "red": int(
                np.count_nonzero(
                    chromatic & ((h_vec < 10) | (h_vec >= 165))
                )
            ),
            "brown": int(
                np.count_nonzero(
                    chromatic & (h_vec >= 10) & (h_vec < 22) & ((v_vec < 140) | (s_vec < 130))
                )
            ),
            "yellow": int(
                np.count_nonzero(
                    chromatic
                    & (
                        ((h_vec >= 10) & (h_vec < 22) & (v_vec >= 140) & (s_vec >= 130))
                        | ((h_vec >= 22) & (h_vec < 36))
                    )
                )
            ),
            "green": int(np.count_nonzero(chromatic & (h_vec >= 36) & (h_vec < 86))),
            "blue": int(np.count_nonzero(chromatic & (h_vec >= 86) & (h_vec < 132))),
        }
        # Remaining violet/magenta hues (132..164) lean toward red/maroon vehicle paint
        counts["red"] += int(np.count_nonzero(chromatic & (h_vec >= 132) & (h_vec < 165)))

        scores = {
            name: round(count / float(total_pixels), 4)
            for name, count in counts.items()
            if count > 0
        }
        if not scores:
            return ColorPrediction(color="unknown", confidence=0.0, scores={})

        best_color, best_ratio = max(scores.items(), key=lambda item: item[1])
        return ColorPrediction(
            color=best_color,
            confidence=round(min(1.0, max(0.0, best_ratio)), 4),
            scores=scores,
        )
