"""Only pass fixed exit codes from media workers to the persistent queue."""
import errno
from enum import IntEnum


class Failure(IntEnum):
    DEPENDENCY = 20
    FFMPEG = 21
    PERMISSION = 22
    DISK_FULL = 23
    PNG = 24
    MODEL_FILES = 25
    MODEL_DOWNLOAD = 26
    MODEL_LOAD = 27
    MODEL_OFFLINE = 28
    MODEL_CHECK = 29
    FRAME_WRITE = 30
    NO_AUDIO = 31


MESSAGES = {
    Failure.NO_AUDIO: '未取得老师路，电脑路也未检出完整音视频流，请检查回放后重新连接',
    Failure.DEPENDENCY: '缺少依赖或运行库，请检查本机 Python 环境和 --deps 目录',
    Failure.FFMPEG: '找不到 FFmpeg 或 ffprobe，请检查安装和 PATH',
    Failure.PERMISSION: '文件被占用或没有写入权限，请关闭占用文件的程序并检查目录权限',
    Failure.DISK_FULL: '磁盘空间不足，请清理输出目录或模型缓存所在磁盘后再试',
    Failure.PNG: '课件图编码失败，请检查 OpenCV 和电脑路画面',
    Failure.FRAME_WRITE: '无法保存课件图，请检查输出目录和可用空间',
    Failure.MODEL_FILES: '转录模型路径不对或文件不完整，请用 --model 指定完整的 faster-whisper 模型目录',
    Failure.MODEL_DOWNLOAD: '转录模型下载失败，请检查网络，或用 --model 指定已下载的模型目录',
    Failure.MODEL_OFFLINE: '离线模式下未找到完整模型，请用 --model 指定本地模型目录',
    Failure.MODEL_LOAD: '转录模型加载失败，请检查模型格式、内存和运行库',
    Failure.MODEL_CHECK: '备用源的模型文件未通过校验，已停止加载，请检查网络或指定本地模型目录',
}


class ReplayError(Exception):
    def __init__(self, code):
        self.code = Failure(code)
        super().__init__(MESSAGES[self.code])


def classify(exc):
    if isinstance(exc, ReplayError):
        return exc.code
    if isinstance(exc, ImportError):
        return Failure.DEPENDENCY
    if isinstance(exc, PermissionError):
        return Failure.PERMISSION
    if isinstance(exc, OSError):
        if exc.errno == errno.ENOSPC or getattr(exc, 'winerror', None) in (39, 112):
            return Failure.DISK_FULL
        if isinstance(exc, FileNotFoundError) and exc.filename in ('ffmpeg', 'ffprobe'):
            return Failure.FFMPEG
    return None
