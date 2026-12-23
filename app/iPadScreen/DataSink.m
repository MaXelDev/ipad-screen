#import "DataSink.h"
#import <sys/socket.h>
#import <netinet/in.h>
#import <arpa/inet.h>
#import <unistd.h>

@implementation DataSink {
    uint16_t _port;
    int _listenFD;
    int _clientFD;
    BOOL _running;
    dispatch_queue_t _q;
}

- (instancetype)initWithPort:(uint16_t)port {
    if ((self = [super init])) {
        _port = port; _listenFD = -1; _clientFD = -1;
        _q = dispatch_queue_create("ipadscreen.data", DISPATCH_QUEUE_SERIAL);
    }
    return self;
}

- (void)start {
    if (_running) return;
    _running = YES;
    dispatch_async(_q, ^{ [self serve]; });
}

- (void)stop {
    _running = NO;
    if (_clientFD >= 0) { close(_clientFD); _clientFD = -1; }
    if (_listenFD >= 0) { close(_listenFD); _listenFD = -1; }
}

- (void)serve {
    while (_running) { [self listenAndServe]; if (_running) usleep(500000); }   // iOS tue la socket en veille : la recréer
}

- (void)listenAndServe {
    _listenFD = socket(AF_INET, SOCK_STREAM, 0);
    if (_listenFD < 0) return;
    int yes = 1;
    setsockopt(_listenFD, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK)   /* câble seulement : iproxy arrive en local, le Wi-Fi est refusé */;
    addr.sin_port = htons(_port);
    if (bind(_listenFD, (struct sockaddr *)&addr, sizeof(addr)) < 0) { close(_listenFD); _listenFD = -1; return; }
    listen(_listenFD, 1);

    while (_running) {
        int c = accept(_listenFD, NULL, NULL);
        if (c < 0) break;
        setsockopt(c, SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof(yes));   // PC parti pendant un envoi : erreur, pas crash
        _clientFD = c;
        NSMutableData *buf = [NSMutableData data];
        char tmp[8192];
        while (_running) {
            ssize_t n = recv(c, tmp, sizeof(tmp), 0);
            if (n <= 0) break;                 // client parti : on repart en accept()
            [buf appendBytes:tmp length:(NSUInteger)n];
            [self drainLines:buf];
        }
        _clientFD = -1; close(c);
    }
    if (_listenFD >= 0) { close(_listenFD); _listenFD = -1; }
}

// Extrait les lignes complètes (séparateur '\n') du tampon et les livre.
- (void)drainLines:(NSMutableData *)buf {
    const char *bytes = (const char *)buf.bytes;
    NSUInteger len = buf.length, start = 0, i;
    for (i = 0; i < len; i++) {
        if (bytes[i] == '\n') {
            NSUInteger lineLen = i - start;
            if (lineLen > 0) {
                NSString *line = [[NSString alloc] initWithBytes:bytes + start
                                                          length:lineLen
                                                        encoding:NSUTF8StringEncoding];
                if (line && self.onLine) {
                    void (^cb)(NSString *) = self.onLine;
                    dispatch_async(dispatch_get_main_queue(), ^{ cb(line); });
                }
            }
            start = i + 1;
        }
    }
    if (start > 0) [buf replaceBytesInRange:NSMakeRange(0, start) withBytes:NULL length:0];
}

- (BOOL)sendLine:(NSString *)line {
    int fd = _clientFD;
    if (fd < 0 || line.length == 0) return NO;
    NSData *d = [[line stringByAppendingString:@"\n"] dataUsingEncoding:NSUTF8StringEncoding];
    ssize_t n = send(fd, d.bytes, d.length, 0);
    return n > 0;
}

- (void)dealloc { [self stop]; }
@end
