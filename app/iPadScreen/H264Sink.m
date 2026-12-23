#import "H264Sink.h"
#import <CoreMedia/CoreMedia.h>
#import <sys/socket.h>
#import <netinet/in.h>
#import <netinet/tcp.h>
#import <arpa/inet.h>
#import <unistd.h>

enum { MSG_CONFIG = 1, MSG_FRAME = 2, MSG_KEYFRAME = 3, OUT_NEED_KEY = 8, OUT_ACK = 9 };

@implementation H264Sink {
    uint16_t _port;
    volatile int _fd;
    CMVideoFormatDescriptionRef _fmt;
    BOOL _needKey;              // image perdue : attendre une image clé plutôt qu'afficher une bouillie
}

- (instancetype)initWithPort:(uint16_t)port {
    if ((self = [super init])) {
        _port = port; _fd = -1;
        _displayLayer = [[AVSampleBufferDisplayLayer alloc] init];
        _displayLayer.videoGravity = AVLayerVideoGravityResizeAspect;
    }
    return self;
}

- (void)setActive:(BOOL)on {
    _active = on;
    int fd = _fd;
    if (!on && fd >= 0) shutdown(fd, SHUT_RDWR);    // réveille recv() ; la boucle referme
}

- (void)start {
    dispatch_async(dispatch_queue_create("ipadscreen.h264", DISPATCH_QUEUE_SERIAL), ^{
        for (;;) { [self listenAndServe]; usleep(500000); }   // iOS tue la socket en veille : la recréer
    });
}

- (void)listenAndServe {
    int l = socket(AF_INET, SOCK_STREAM, 0), yes = 1;
    if (l < 0) return;
    setsockopt(l, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
    struct sockaddr_in a = {0};
    a.sin_family = AF_INET; a.sin_port = htons(_port);
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);     // câble seulement
    if (bind(l, (struct sockaddr *)&a, sizeof(a)) == 0 && listen(l, 1) == 0) {
        int c;
        while ((c = accept(l, NULL, NULL)) >= 0) {
            if (self.active) {
                setsockopt(c, SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof(yes));
                setsockopt(c, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof(yes));
                _fd = c;
                if (send(c, "R", 1, 0) == 1) [self receive:c];
                _fd = -1;
            }
            close(c);
        }
    }
    close(l);
}

static BOOL readAll(int fd, void *buf, size_t n) {
    uint8_t *p = buf;
    while (n) { ssize_t r = recv(fd, p, n, 0); if (r <= 0) return NO; p += r; n -= r; }
    return YES;
}

- (void)receive:(int)fd {
    BOOL shown = NO;
    _needKey = YES;
    uint8_t h[5];
    while (self.active && readAll(fd, h, 5)) {
        uint32_t len = (uint32_t)h[0] << 24 | h[1] << 16 | h[2] << 8 | h[3];
        if (len == 0 || len > 8 << 20) break;
        uint8_t *data = malloc(len);
        if (!data) break;
        if (!readAll(fd, data, len)) { free(data); break; }
        @autoreleasepool {
            if (h[4] == MSG_CONFIG) { [self setConfig:data length:len]; free(data); }
            else {
                [self show:data length:len key:h[4] == MSG_KEYFRAME];   // prend possession de data
                [self sendKind:OUT_ACK slot:0 x:0 y:0];
                if (!shown) { shown = YES; [self stream:YES]; }
            }
        }
    }
    [_displayLayer flushAndRemoveImage];
    if (_fmt) { CFRelease(_fmt); _fmt = NULL; }
    [self stream:NO];
}

- (void)stream:(BOOL)on { dispatch_async(dispatch_get_main_queue(), ^{ self.displayLayer.hidden = !on; if (self.onStream) self.onStream(on); }); }

// avcC : [5 octets][nb SPS][len16][SPS][nb PPS][len16][PPS]
- (void)setConfig:(const uint8_t *)d length:(size_t)n {
    if (n < 8) return;
    size_t sl = d[6] << 8 | d[7], o = 8 + sl;
    if (o + 3 > n) return;
    size_t pl = d[o + 1] << 8 | d[o + 2];
    if (o + 3 + pl > n) return;
    const uint8_t *sets[2] = { d + 8, d + o + 3 };
    size_t sizes[2] = { sl, pl };
    if (_fmt) { CFRelease(_fmt); _fmt = NULL; }
    if (CMVideoFormatDescriptionCreateFromH264ParameterSets(NULL, 2, sets, sizes, 4, &_fmt) != noErr) _fmt = NULL;
}

- (void)show:(uint8_t *)data length:(size_t)n key:(BOOL)key {
    if (_displayLayer.status == AVQueuedSampleBufferRenderingStatusFailed) { [_displayLayer flush]; _needKey = YES; }
    if (key) _needKey = NO;
    if (!_fmt || _needKey || !_displayLayer.isReadyForMoreMediaData) {
        free(data); _needKey = YES;
        [self sendKind:OUT_NEED_KEY slot:0 x:0 y:0];
        return;
    }
    CMBlockBufferRef bb = NULL;
    if (CMBlockBufferCreateWithMemoryBlock(NULL, data, n, kCFAllocatorMalloc, NULL, 0, n, 0, &bb) != noErr) { free(data); return; }
    CMSampleBufferRef sb = NULL;
    if (CMSampleBufferCreate(NULL, bb, true, NULL, NULL, _fmt, 1, 0, NULL, 1, &n, &sb) == noErr) {
        CFMutableDictionaryRef at = (CFMutableDictionaryRef)CFArrayGetValueAtIndex(CMSampleBufferGetSampleAttachmentsArray(sb, true), 0);
        CFDictionarySetValue(at, kCMSampleAttachmentKey_DisplayImmediately, kCFBooleanTrue);
        [_displayLayer enqueueSampleBuffer:sb];
        CFRelease(sb);
    }
    CFRelease(bb);
}

- (void)sendKind:(uint8_t)kind slot:(uint8_t)slot x:(CGFloat)x y:(CGFloat)y {
    int fd = _fd;
    if (fd < 0) return;
    uint16_t X = x * 65535, Y = y * 65535;
    uint8_t m[6] = { kind, slot, X >> 8, X & 255, Y >> 8, Y & 255 };
    send(fd, m, sizeof(m), 0);
}
@end
