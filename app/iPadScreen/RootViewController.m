#import "RootViewController.h"
#import "H264Sink.h"
#import "DataSink.h"

@interface RootViewController () <UIWebViewDelegate>
@property (nonatomic, strong) UIWebView *web;
@property (nonatomic, strong) UIView *videoView;
@property (nonatomic, strong) H264Sink *sink;
@property (nonatomic, strong) DataSink *dataSink;
@property (nonatomic, strong) UIButton *toggle;
@property (nonatomic, strong) UILabel *statusLabel;
@property (nonatomic, assign) BOOL screenMode, streaming, away, saving;
@property (nonatomic, assign) CGFloat userBrightness;
@property (nonatomic, copy) NSString *dashboardURL;
@property (nonatomic, assign) uint16_t listenPort;
@property (nonatomic, assign) uint16_t dataPort;
@end

extern CGImageRef UIGetScreenImage(void);

// Vue du 2e écran : transmet chaque doigt au PC.
@interface ScreenView : UIView
@property (nonatomic, strong) H264Sink *sink;
@end
@implementation ScreenView { UITouch * __unsafe_unretained _slots[10]; }   // comparaison d'adresses seulement
- (instancetype)initWithFrame:(CGRect)f {
    if ((self = [super initWithFrame:f])) { self.multipleTouchEnabled = YES; self.backgroundColor = [UIColor blackColor]; }
    return self;
}
- (void)send:(NSSet *)touches kind:(uint8_t)kind {
    CGSize z = self.bounds.size;
    for (UITouch *t in touches) {
        int s = 0;
        while (s < 10 && _slots[s] != (kind == 0 ? nil : t)) s++;
        if (s == 10) continue;
        _slots[s] = kind == 2 ? nil : t;
        CGPoint p = [t locationInView:self];
        [self.sink sendKind:kind slot:s x:MAX(0, MIN(1, p.x / z.width)) y:MAX(0, MIN(1, p.y / z.height))];
    }
}
- (void)touchesBegan:(NSSet *)t withEvent:(UIEvent *)e { [self send:t kind:0]; }
- (void)touchesMoved:(NSSet *)t withEvent:(UIEvent *)e { [self send:t kind:1]; }
- (void)touchesEnded:(NSSet *)t withEvent:(UIEvent *)e { [self send:t kind:2]; }
- (void)touchesCancelled:(NSSet *)t withEvent:(UIEvent *)e { [self send:t kind:2]; }
@end

@implementation RootViewController

- (void)loadConfig {
    self.dashboardURL = @"http://192.168.1.10:8080";
    self.listenPort = 5901;
    self.dataPort = 5902;
    NSString *path = [[NSBundle mainBundle] pathForResource:@"config" ofType:@"plist"];
    NSDictionary *cfg = path ? [NSDictionary dictionaryWithContentsOfFile:path] : nil;
    if (cfg[@"dashboardURL"]) self.dashboardURL = cfg[@"dashboardURL"];
    if (cfg[@"listenPort"]) self.listenPort = (uint16_t)[cfg[@"listenPort"] intValue];
    if (cfg[@"dataPort"]) self.dataPort = (uint16_t)[cfg[@"dataPort"] intValue];
}

- (void)viewDidLoad {
    [super viewDidLoad];
    [self loadConfig];
    self.view.backgroundColor = [UIColor blackColor];

    // Dashboard (UIWebView, compatible iOS 9)
    self.web = [[UIWebView alloc] initWithFrame:self.view.bounds];
    self.web.delegate = self;
    self.web.scalesPageToFit = NO;
    self.web.dataDetectorTypes = UIDataDetectorTypeNone;
    self.web.backgroundColor = [UIColor blackColor];
    self.web.opaque = NO;
    self.web.scrollView.bounces = NO;
    [self.view addSubview:self.web];
    [self reloadDashboard];

    // 2e écran : vue tactile + vidéo, cachée au départ
    self.sink = [[H264Sink alloc] initWithPort:self.listenPort];
    ScreenView *sv = [[ScreenView alloc] initWithFrame:self.view.bounds];
    sv.sink = self.sink;
    self.videoView = sv;
    self.videoView.hidden = YES;
    [self.videoView.layer addSublayer:self.sink.displayLayer];
    [self.view addSubview:self.videoView];
    UITapGestureRecognizer *three = [[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(toggleMode)];
    three.numberOfTouchesRequired = 3;
    [self.videoView addGestureRecognizer:three];
    __weak typeof(self) ws = self;
    self.sink.onStream = ^(BOOL on) { ws.streaming = on; if (ws.screenMode) { if (on) [ws showHint]; else [ws showWaiting]; } };
    [self.sink start];

    // Données du dashboard poussées par le PC via le câble (JSON par ligne)
    self.dataSink = [[DataSink alloc] initWithPort:self.dataPort];
    self.dataSink.onLine = ^(NSString *line) {
        NSString *js = [NSString stringWithFormat:@"if(window.applyData){window.applyData(%@);}", line];
        [ws.web stringByEvaluatingJavaScriptFromString:js];
    };
    [self.dataSink start];

    // Bouton de bascule (flottant, coin haut droit)
    self.toggle = [UIButton buttonWithType:UIButtonTypeCustom];
    self.toggle.titleLabel.font = [UIFont systemFontOfSize:15];
    self.toggle.backgroundColor = [UIColor colorWithWhite:0.1 alpha:0.75];
    self.toggle.layer.cornerRadius = 8;
    [self.toggle setTitleColor:[UIColor whiteColor] forState:UIControlStateNormal];
    [self.toggle addTarget:self action:@selector(toggleMode) forControlEvents:UIControlEventTouchUpInside];
    [self.view addSubview:self.toggle];

    // Libellé d'état (mode 2e écran)
    self.statusLabel = [[UILabel alloc] init];
    self.statusLabel.textColor = [UIColor whiteColor];
    self.statusLabel.font = [UIFont systemFontOfSize:14];
    self.statusLabel.backgroundColor = [UIColor colorWithWhite:0.1 alpha:0.75];
    self.statusLabel.layer.cornerRadius = 10; self.statusLabel.clipsToBounds = YES;
    self.statusLabel.textAlignment = NSTextAlignmentCenter;
    [self.view addSubview:self.statusLabel];

    // Sur batterie sans PC : écran très sombre, puis veille autorisée quand la batterie est basse
    [UIDevice currentDevice].batteryMonitoringEnabled = YES;
    NSNotificationCenter *nc = [NSNotificationCenter defaultCenter];
    for (NSString *n in @[UIDeviceBatteryStateDidChangeNotification, UIDeviceBatteryLevelDidChangeNotification, UIApplicationDidBecomeActiveNotification])
        [nc addObserver:self selector:@selector(updatePower) name:n object:nil];
    [nc addObserver:self selector:@selector(restoreBrightness) name:UIApplicationWillResignActiveNotification object:nil];

    [self updateUI];
}

- (void)setPCAway:(BOOL)on {
    self.away = on;
    if (on && self.screenMode && !self.streaming) [self setScreen:NO];      // PC éteint pendant le 2e écran : montrer l'horloge
    [self updatePower];
}

- (void)updatePower {
    UIDevice *d = [UIDevice currentDevice];
    BOOL save = self.away && !self.streaming && d.batteryState == UIDeviceBatteryStateUnplugged;
    if (save && !self.saving) {
        self.saving = YES; self.userBrightness = [UIScreen mainScreen].brightness;
        [UIScreen mainScreen].brightness = MIN(self.userBrightness, .1);
    } else if (!save) [self restoreBrightness];
    [UIApplication sharedApplication].idleTimerDisabled = !(save && d.batteryLevel <= .2);
    if (d.batteryLevel >= 0)                            // -1 = inconnu
        [self.web stringByEvaluatingJavaScriptFromString:[NSString stringWithFormat:@"if(window.battery){window.battery(%d,%d);}",
            (int)lroundf(d.batteryLevel * 100), d.batteryState != UIDeviceBatteryStateUnplugged]];
}

- (void)restoreBrightness {
    if (!self.saving) return;
    self.saving = NO; [UIScreen mainScreen].brightness = self.userBrightness;
}

- (void)reloadDashboard {
    // 100 % câble : page embarquée, données injectées par DataSink. URL = secours si la page manque.
    NSString *p = [[NSBundle mainBundle] pathForResource:@"dashboard" ofType:@"html"];
    if (p) {
        NSString *html = [NSString stringWithContentsOfFile:p encoding:NSUTF8StringEncoding error:nil];
        if (html.length) { [self.web loadHTMLString:html baseURL:nil]; return; }
    }
    NSURL *u = [NSURL URLWithString:self.dashboardURL];
    if (u) [self.web loadRequest:[NSURLRequest requestWithURL:u]];
}

- (void)toggleMode { [self setScreen:!self.screenMode]; }

- (void)setScreen:(BOOL)on {
    if (on == self.screenMode) return;
    self.screenMode = on;
    self.sink.active = on;                              // la page reste vivante : ne pas la recharger
    if (on) {
        [self showWaiting];
        [self.dataSink sendLine:@"{\"cmd\":\"screen\"}"];   // le PC lance l'émetteur
    }
    [self updateUI];
}

- (void)showWaiting {
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    self.statusLabel.text = @"Connexion au PC…";
    self.statusLabel.alpha = self.toggle.alpha = 1;
    [self performSelector:@selector(showHelp) withObject:nil afterDelay:8];
}

- (void)showHelp { self.statusLabel.text = @"Le PC ne répond pas. Lance IpadDash sur le PC, puis touche « Dashboard » et recommence."; }

// L'image est là : rappeler le geste de sortie quelques secondes, puis ne rien laisser par-dessus l'écran.
- (void)showHint {
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    self.statusLabel.text = @"Touche avec 3 doigts pour revenir au dashboard";
    self.statusLabel.alpha = self.toggle.alpha = 1;
    [UIView animateWithDuration:.6 delay:3 options:0 animations:^{ self.statusLabel.alpha = self.toggle.alpha = 0; } completion:nil];
}

- (void)updateUI {
    self.videoView.hidden = !self.screenMode;
    self.web.hidden = self.screenMode;
    self.statusLabel.hidden = !self.screenMode;
    self.toggle.hidden = !self.screenMode;              // en mode dashboard : tuile « 2e écran » de la page
    [self.toggle setTitle:@"Dashboard" forState:UIControlStateNormal];
}

- (void)viewDidLayoutSubviews {
    [super viewDidLayoutSubviews];
    CGRect b = self.view.bounds;
    self.web.frame = b;
    self.videoView.frame = b;
    [CATransaction begin]; [CATransaction setDisableActions:YES];
    self.sink.displayLayer.frame = self.videoView.bounds;
    [CATransaction commit];
    self.toggle.frame = CGRectMake(b.size.width - 118, 14, 104, 34);
    self.statusLabel.frame = CGRectMake((b.size.width - 640) / 2, b.size.height - 64, 640, 40);
}

// Appui bouton dans la webview : la page navigue vers ipadcmd://<id> -> on renvoie l'id au PC.
- (BOOL)webView:(UIWebView *)wv shouldStartLoadWithRequest:(NSURLRequest *)req
 navigationType:(UIWebViewNavigationType)nt {
    if ([req.URL.scheme isEqualToString:@"ipadcmd"]) {
        NSString *cmd = req.URL.host ?: @"";
        if ([cmd isEqualToString:@"screen"]) [self performSelector:@selector(toggleMode) withObject:nil afterDelay:0.1];
        else if ([cmd isEqualToString:@"away"] || [cmd isEqualToString:@"back"]) [self setPCAway:[cmd isEqualToString:@"away"]];
        else if ([cmd isEqualToString:@"battery"]) [self performSelector:@selector(updatePower) withObject:nil afterDelay:0];   // page (re)chargée
        else if (cmd.length) [self.dataSink sendLine:[NSString stringWithFormat:@"{\"cmd\":\"%@\"}", cmd]];
        return NO;
    }
    return YES;
}

// ipadscreen://shot : capture de la vue (vérification depuis le PC par SSH).
- (void)saveShot {
    CGImageRef img = UIGetScreenImage();                // API privée : seule à voir aussi la vidéo
    if (!img) return;
    [UIImagePNGRepresentation([UIImage imageWithCGImage:img]) writeToFile:@"/var/mobile/Media/ipadscreen-shot.png" atomically:YES];
    CGImageRelease(img);
}

- (BOOL)prefersStatusBarHidden { return YES; }
- (UIInterfaceOrientationMask)supportedInterfaceOrientations { return UIInterfaceOrientationMaskLandscape; }
@end
