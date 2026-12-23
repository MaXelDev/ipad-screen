#import "AppDelegate.h"
#import "RootViewController.h"
@implementation AppDelegate
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)opts {
    self.window = [[UIWindow alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    self.window.rootViewController = [[RootViewController alloc] init];
    [self.window makeKeyAndVisible];
    [[UIApplication sharedApplication] setStatusBarHidden:YES];
    [[UIApplication sharedApplication] setIdleTimerDisabled:YES]; // ne pas éteindre l'écran
    return YES;
}
- (BOOL)application:(UIApplication *)app openURL:(NSURL *)url options:(NSDictionary<NSString *, id> *)o {
    if ([url.host isEqualToString:@"shot"]) [(RootViewController *)self.window.rootViewController performSelector:@selector(saveShot) withObject:nil afterDelay:1];
    // ipadscreen://screen et ipadscreen://dashboard : changer de mode depuis le PC
    if ([url.host isEqualToString:@"screen"] || [url.host isEqualToString:@"dashboard"])
        [(RootViewController *)self.window.rootViewController setScreen:[url.host isEqualToString:@"screen"]];
    return YES;
}
@end
