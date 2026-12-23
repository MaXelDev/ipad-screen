#import <Foundation/Foundation.h>

// Écoute en TCP (le PC se connecte par le câble via iproxy) et livre les données
// du dashboard ligne par ligne (une ligne = un objet JSON). onLine est appelé sur le thread principal.
@interface DataSink : NSObject
- (instancetype)initWithPort:(uint16_t)port;
- (void)start;
- (void)stop;
- (BOOL)sendLine:(NSString *)line;   // renvoie une ligne au PC (ex. appui bouton) ; NO si pas connecté
@property (nonatomic, copy) void (^onLine)(NSString *jsonLine);
@end
