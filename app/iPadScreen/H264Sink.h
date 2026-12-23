#import <UIKit/UIKit.h>
#import <AVFoundation/AVFoundation.h>

// Reçoit la vidéo du PC par le câble et l'affiche ; renvoie accusés de réception et touchers.
// Protocole décrit en tête de pc-pipeline/second_screen.py.
@interface H264Sink : NSObject
- (instancetype)initWithPort:(uint16_t)port;
- (void)start;                                  // écoute en permanence ; n'accepte le PC que si active
- (void)sendKind:(uint8_t)kind slot:(uint8_t)slot x:(CGFloat)x y:(CGFloat)y;   // x, y entre 0 et 1
@property (nonatomic, assign) BOOL active;      // mode 2e écran ; NO coupe la liaison
@property (nonatomic, copy) void (^onStream)(BOOL on);   // première image reçue / liaison perdue (thread principal)
@property (nonatomic, readonly) AVSampleBufferDisplayLayer *displayLayer;
@end
