#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
@interface Controller:NSObject<NSApplicationDelegate,NSWindowDelegate,WKNavigationDelegate,WKUIDelegate>
@property(strong) NSTask *child;
@property(strong) NSWindow *window;
@property(strong) WKWebView *view;
@property(strong) NSURL *origin;
@property(strong) NSPipe *pipe;
@property(strong) NSMutableData *buffer;
@property BOOL quitting;
@end
@implementation Controller
-(void)applicationDidFinishLaunching:(NSNotification*)n {
    NSMenu *menu=[NSMenu new];NSMenuItem *item=[NSMenuItem new];[menu addItem:item];
    item.submenu=[NSMenu new];[item.submenu addItemWithTitle:@"Quit BYOB" action:@selector(terminate:) keyEquivalent:@"q"];
    NSMenuItem *edit=[NSMenuItem new];[menu addItem:edit];edit.submenu=[[NSMenu alloc] initWithTitle:@"Edit"];
    for(NSString *name in @[@"Undo",@"Cut",@"Copy",@"Paste",@"Select All"]){
        NSUInteger i=[@[@"Undo",@"Cut",@"Copy",@"Paste",@"Select All"] indexOfObject:name];
        [edit.submenu addItemWithTitle:name action:NSSelectorFromString(@[@"undo:",@"cut:",@"copy:",@"paste:",@"selectAll:"][i]) keyEquivalent:@[@"z",@"x",@"c",@"v",@"a"][i]];
    }
    [NSApp setMainMenu:menu];
    self.window=[[NSWindow alloc] initWithContentRect:NSMakeRect(0,0,1040,730) styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskMiniaturizable|NSWindowStyleMaskClosable|NSWindowStyleMaskResizable backing:NSBackingStoreBuffered defer:NO];
    self.window.releasedWhenClosed=NO;self.window.delegate=self;
    self.window.title=@"BYOB · Bring Your Own Brain";self.window.minSize=NSMakeSize(480,440);
    NSTextField *label=[NSTextField wrappingLabelWithString:@"Preparing your private workspace…\n\nFirst launch needs an internet connection."];
    label.frame=NSMakeRect(40,310,400,100);label.font=[NSFont systemFontOfSize:18];
    [self.window.contentView addSubview:label];[self.window center];[self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
    NSURL *root=[[NSBundle mainBundle] resourceURL];
    self.child=[NSTask new];self.child.executableURL=[NSURL fileURLWithPath:@"/bin/sh"];
    self.child.arguments=@[[[root URLByAppendingPathComponent:@"byob-mac.sh"] path]];
    self.child.currentDirectoryURL=root;
    NSMutableDictionary *env=[NSProcessInfo.processInfo.environment mutableCopy];env[@"BYOB_APP_WINDOW"]=@"1";self.child.environment=env;
    self.buffer=[NSMutableData data];self.pipe=[NSPipe pipe];self.child.standardOutput=self.pipe;
    __weak Controller *owner=self;
    self.pipe.fileHandleForReading.readabilityHandler=^(NSFileHandle *h){
        NSData *block=h.availableData;if(!block.length){h.readabilityHandler=nil;return;}
        dispatch_async(dispatch_get_main_queue(),^{[owner receive:block];});
    };
    self.child.terminationHandler=^(NSTask *task){
        dispatch_async(dispatch_get_main_queue(),^{
            if(owner.quitting){[NSApp replyToApplicationShouldTerminate:YES];return;}
            if(task.terminationStatus!=0){
                NSAlert *a=[NSAlert new];a.messageText=@"BYOB could not start";
                a.informativeText=@"Check your connection and free space. Close any other copy of BYOB and try again. Your models are saved.";
                [a runModal];
            }
            [NSApp terminate:nil];
        });
    };
    NSError *err=nil;
    if(![self.child launchAndReturnError:&err]){[[NSAlert alertWithError:err] runModal];[NSApp terminate:nil];}
}
-(void)receive:(NSData*)block {
    if(self.view)return;
    [self.buffer appendData:block];
    if(self.buffer.length>65536){[self.buffer setLength:0];return;}
    NSString *text=[[NSString alloc]initWithData:self.buffer encoding:NSUTF8StringEncoding];
    NSRegularExpression *re=[NSRegularExpression regularExpressionWithPattern:@"(?m)^BYOB-UI (http://127\\.0\\.0\\.1:[0-9]{1,5}/#[a-zA-Z0-9_-]{43})\\n" options:0 error:nil];
    NSTextCheckingResult *m=[re firstMatchInString:text options:0 range:NSMakeRange(0,text.length)];
    if(!m)return;
    self.origin=[NSURL URLWithString:[text substringWithRange:[m rangeAtIndex:1]]];[self.buffer setLength:0];
    WKWebViewConfiguration *config=[WKWebViewConfiguration new];config.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
    self.view=[[WKWebView alloc]initWithFrame:self.window.contentView.bounds configuration:config];
    self.view.navigationDelegate=self;self.view.UIDelegate=self;
    self.window.contentView=self.view;[self.window makeFirstResponder:self.view];
    [self.view loadRequest:[NSURLRequest requestWithURL:self.origin]];
}
-(void)webView:(WKWebView*)v decidePolicyForNavigationAction:(WKNavigationAction*)a decisionHandler:(void (^)(WKNavigationActionPolicy))decide {
    NSURL *u=a.request.URL;
    BOOL local=[u.scheme isEqual:@"http"] && [u.host isEqual:@"127.0.0.1"] && [u.port isEqual:self.origin.port] && [u.path isEqual:@"/"];
    if(!local && a.navigationType==WKNavigationTypeLinkActivated && [u.scheme isEqual:@"https"])[NSWorkspace.sharedWorkspace openURL:u];
    decide(local?WKNavigationActionPolicyAllow:WKNavigationActionPolicyCancel);
}
-(void)webView:(WKWebView*)v runJavaScriptConfirmPanelWithMessage:(NSString*)msg initiatedByFrame:(WKFrameInfo*)frame completionHandler:(void (^)(BOOL))reply {
    NSAlert *a=[NSAlert new];a.messageText=msg;[a addButtonWithTitle:@"Continue"];[a addButtonWithTitle:@"Cancel"];
    [a beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse r){reply(r==NSAlertFirstButtonReturn);}];
}
-(BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication*)app{return YES;}
-(NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication*)app {
    if(!self.child.running)return NSTerminateNow;
    self.quitting=YES;
    if(self.origin){
        NSMutableURLRequest *r=[NSMutableURLRequest requestWithURL:[NSURL URLWithString:@"/quit" relativeToURL:self.origin].absoluteURL];
        r.HTTPMethod=@"POST";r.HTTPBody=[@"{}" dataUsingEncoding:NSUTF8StringEncoding];
        [r setValue:[@"Bearer " stringByAppendingString:self.origin.fragment] forHTTPHeaderField:@"Authorization"];
        [[[NSURLSession sharedSession] dataTaskWithRequest:r] resume];
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,8*NSEC_PER_SEC),dispatch_get_main_queue(),^{if(self.child.running)[self.child terminate];});
    }else [self.child terminate];
    return NSTerminateLater;
}
@end
int main(void){@autoreleasepool{
    NSApplication *app=NSApplication.sharedApplication;
    __attribute__((objc_precise_lifetime)) Controller *c=[Controller new];app.delegate=c;[app run];return 0;
}}
