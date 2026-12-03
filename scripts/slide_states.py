"""Conservative animation-state candidates, not semantic slide grouping."""
import cv2
import numpy as np

def thumbnail(frame):
    return cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (640, 360), interpolation=cv2.INTER_AREA)

def changed(before, after):
    mask = (cv2.absdiff(before, after) >= 20).astype(np.uint8)
    # Ignore the recorder clock corner, never the formula/page-number footer.
    mask[:14, :240] = 0
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    return bool(len(stats) > 1 and np.any(stats[1:, cv2.CC_STAT_AREA] >= 12))

class StableStates:
    """Emit the last unmodified frame of each stable animation state."""
    def __init__(self, emit, minimum_samples=2):
        self.emit, self.minimum_samples = emit, minimum_samples
        self.anchor = self.frame = None
        self.count = 0
        self.start = self.end = 0

    def push(self, frame, seconds):
        small = thumbnail(frame)
        if self.anchor is None or changed(self.anchor, small):
            self.flush()
            self.anchor, self.start, self.count = small, seconds, 0
        # Compare to the plateau anchor to catch slow cumulative changes too.
        self.count += 1
        self.frame, self.end = frame.copy(), seconds

    def flush(self):
        if self.frame is not None and self.count >= self.minimum_samples:
            self.emit(self.frame, self.start, self.end, self.count)
        self.frame = self.anchor = None
        self.count = 0
