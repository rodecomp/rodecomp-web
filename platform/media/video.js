// Local browser-native playback only. Bink content requires an approved conversion.
export function openVideo(blob, {signal, loop = false} = {}) {
    if (!(blob instanceof Blob) || !['video/webm','video/mp4'].includes(blob.type))
        throw new TypeError('Expected a local WebM or MP4 video');
    if (!blob.size || blob.size > 64*1024*1024) throw new RangeError('Video size exceeds local playback limits');
    signal?.throwIfAborted();
    const video = document.createElement('video');
    if (!video.canPlayType(blob.type)) throw new Error('Unsupported video container');
    video.playsInline = true;
    video.controls = true;
    video.loop = loop;
    video.preload = 'auto';
    const url = URL.createObjectURL(blob);
    let closed = false;
    let rejectLoad;
    const ready = new Promise((resolve,reject) => {
        rejectLoad = reject;
        video.onloadeddata = () => {
            if (!video.videoWidth || !video.videoHeight || video.videoWidth*video.videoHeight > 3840*2160 ||
                !Number.isFinite(video.duration) || video.duration <= 0) {
                close(new RangeError('Unsupported dimensions or duration'));
                return;
            }
            resolve({width:video.videoWidth,height:video.videoHeight,duration:video.duration});
        };
        video.onerror = () => close(new Error('Video decode failed'));
    });
    const abort = () => close(signal.reason);
    function close(reason = new DOMException('Playback cancelled','AbortError')) {
        if (closed) return;
        closed = true;
        signal?.removeEventListener('abort',abort);
        video.onerror = video.onloadeddata = null;
        video.pause();
        video.removeAttribute('src');
        video.load();
        URL.revokeObjectURL(url);
        rejectLoad(reason);
    }
    signal?.addEventListener('abort',abort,{once:true});
    video.src = url;
    return {video,ready,close};
}
