'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, RotateCcw, X } from 'lucide-react';

type Props = {
  open: boolean;
  language: string;
  onClose: () => void;
  onCapture: (file: File) => void;
  onUploadInstead?: () => void;
};

const TEXT = {
  zh: {
    title: '拍一张脸部照片',
    hint: '正对镜头，光线均匀，不要戴眼镜',
    take: '拍照',
    retake: '重拍',
    use: '使用这张',
    starting: '正在打开摄像头…',
    denied: '没有摄像头权限。请在浏览器地址栏左侧允许使用摄像头，或改为上传照片。',
    none: '没有找到可用的摄像头，可以改为上传照片。',
    upload: '改为上传照片',
    close: '关闭',
  },
  en: {
    title: 'Take a face photo',
    hint: 'Face the camera in even light, glasses off',
    take: 'Take photo',
    retake: 'Retake',
    use: 'Use this photo',
    starting: 'Opening the camera…',
    denied: 'Camera access was blocked. Allow the camera in your browser’s address bar, or upload a photo instead.',
    none: 'No camera was found. You can upload a photo instead.',
    upload: 'Upload a photo instead',
    close: 'Close',
  },
};

/** A Photo Booth-style camera: live mirrored preview, take, retake, use. Hands the parent a JPEG File. */
export function CameraCapture({ open, language, onClose, onCapture, onUploadInstead }: Props) {
  const t = language === 'zh' ? TEXT.zh : TEXT.en;
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [status, setStatus] = useState<'starting' | 'live' | 'denied' | 'none'>('starting');
  const [shot, setShot] = useState<{ url: string; blob: Blob } | null>(null);

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }, []);

  const start = useCallback(async () => {
    setStatus('starting');
    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus('none');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 960 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => undefined);
      }
      setStatus('live');
    } catch (err) {
      const name = (err as DOMException)?.name;
      setStatus(name === 'NotAllowedError' || name === 'SecurityError' ? 'denied' : 'none');
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    setShot(null);
    start();
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
      stop();
    };
  }, [open, start, stop, onClose]);

  useEffect(() => () => {
    if (shot) URL.revokeObjectURL(shot.url);
  }, [shot]);

  const take = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d')?.drawImage(video, 0, 0);
    canvas.toBlob(
      (blob) => {
        if (blob) setShot({ url: URL.createObjectURL(blob), blob });
      },
      'image/jpeg',
      0.92
    );
  };

  const use = () => {
    if (!shot) return;
    const stamp = new Date().toISOString().replace(/[-:]/g, '').replace('T', '_').slice(0, 15);
    onCapture(new File([shot.blob], `camera_${stamp}.jpg`, { type: 'image/jpeg' }));
    onClose();
  };

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={t.title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onClick={onClose}
    >
      <div className="w-full max-w-lg overflow-hidden rounded-3xl bg-white shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between px-5 pt-4 pb-2">
          <div>
            <h2 className="text-base font-medium text-slate-900">{t.title}</h2>
            <p className="text-xs text-slate-500">{t.hint}</p>
          </div>
          <button onClick={onClose} aria-label={t.close} className="rounded-full p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="relative mx-5 aspect-[4/3] overflow-hidden rounded-2xl bg-slate-900">
          {/* mirrored like a mirror; the saved photo is not flipped */}
          <video
            ref={videoRef}
            playsInline
            muted
            className={`h-full w-full -scale-x-100 object-cover ${shot || status !== 'live' ? 'invisible' : ''}`}
          />
          {shot && <img src={shot.url} alt="" className="absolute inset-0 h-full w-full -scale-x-100 object-cover" />}
          {status !== 'live' && !shot && (
            <div className="absolute inset-0 flex items-center justify-center p-6 text-center text-sm text-slate-200">
              {status === 'starting' ? t.starting : status === 'denied' ? t.denied : t.none}
            </div>
          )}
        </div>

        <div className="flex items-center justify-center gap-3 px-5 py-4">
          {shot ? (
            <>
              <button
                onClick={() => setShot(null)}
                className="flex items-center gap-1.5 rounded-full border border-slate-200 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
              >
                <RotateCcw className="h-4 w-4" />
                {t.retake}
              </button>
              <button onClick={use} className="rounded-full bg-slate-800 px-5 py-2 text-sm font-medium text-white hover:bg-slate-700">
                {t.use}
              </button>
            </>
          ) : status === 'live' ? (
            <button
              onClick={take}
              aria-label={t.take}
              className="flex h-14 w-14 items-center justify-center rounded-full border-4 border-slate-200 bg-slate-800 text-white transition-transform hover:scale-105"
            >
              <Camera className="h-6 w-6" />
            </button>
          ) : (
            status !== 'starting' &&
            onUploadInstead && (
              <button
                onClick={() => {
                  onClose();
                  onUploadInstead();
                }}
                className="rounded-full bg-slate-800 px-5 py-2 text-sm font-medium text-white hover:bg-slate-700"
              >
                {t.upload}
              </button>
            )
          )}
        </div>
      </div>
    </div>
  );
}
