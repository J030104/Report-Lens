// Native Finder launcher. The Python-free CLI remains usable on its own.
#import <Cocoa/Cocoa.h>
#include <signal.h>
#include <unistd.h>

@interface ReportLensLauncher : NSObject <NSApplicationDelegate>
@property NSTask *server;
@property NSURL *logURL;
@property BOOL quitting;
@end

@implementation ReportLensLauncher
- (void)showError:(NSString *)message {
    NSAlert *alert = [[NSAlert alloc] init];
    alert.messageText = @"ReportLens could not start";
    alert.informativeText = message;
    [alert addButtonWithTitle:@"OK"];
    [alert runModal];
}
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    NSString *binary = [[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:@"reportlens"];
    NSURL *base = [[[NSFileManager defaultManager] URLsForDirectory:NSApplicationSupportDirectory inDomains:NSUserDomainMask] firstObject];
    NSURL *directory = [base URLByAppendingPathComponent:@"ReportLens" isDirectory:YES];
    NSError *error = nil;
    if (![[NSFileManager defaultManager] createDirectoryAtURL:directory withIntermediateDirectories:YES attributes:@{NSFilePosixPermissions:@0700} error:&error]) {
        [self showError:error.localizedDescription];
        [NSApp terminate:nil];
        return;
    }
    self.logURL = [directory URLByAppendingPathComponent:@"app-launch.log"];
    if (![[NSFileManager defaultManager] createFileAtPath:self.logURL.path contents:nil attributes:@{NSFilePosixPermissions:@0600}]) {
        [self showError:[NSString stringWithFormat:@"Cannot write the startup log at %@.", self.logURL.path]];
        [NSApp terminate:nil];
        return;
    }
    NSFileHandle *log = [NSFileHandle fileHandleForWritingAtPath:self.logURL.path];
    self.server = [[NSTask alloc] init];
    self.server.executableURL = [NSURL fileURLWithPath:binary];
    self.server.arguments = @[];
    self.server.currentDirectoryURL = directory;
    self.server.standardOutput = log;
    self.server.standardError = log;
    __weak ReportLensLauncher *weakSelf = self;
    self.server.terminationHandler = ^(NSTask *task) {
        dispatch_async(dispatch_get_main_queue(), ^{
            ReportLensLauncher *owner = weakSelf;
            if (!owner || owner.quitting) return;
            if (task.terminationStatus != 0) {
                NSString *details = [NSString stringWithContentsOfURL:owner.logURL encoding:NSUTF8StringEncoding error:nil];
                [owner showError:[NSString stringWithFormat:@"%@\n\nStartup log: %@", details ?: @"The local viewer stopped unexpectedly.", owner.logURL.path]];
            }
            [NSApp terminate:nil];
        });
    };
    if (![self.server launchAndReturnError:&error]) {
        [log closeFile];
        [self showError:[NSString stringWithFormat:@"%@\n\nKeep ReportLens.app intact and try opening it again.", error.localizedDescription]];
        [NSApp terminate:nil];
        return;
    }
    [log closeFile];
}
- (void)openViewer:(id)sender {
    NSString *log = [NSString stringWithContentsOfURL:self.logURL encoding:NSUTF8StringEncoding error:nil];
    for (NSString *line in [log componentsSeparatedByString:@"\n"]) {
        if ([line hasPrefix:@"ReportLens is ready: "]) {
            NSURL *url = [NSURL URLWithString:[line substringFromIndex:[@"ReportLens is ready: " length]]];
            if (url) [[NSWorkspace sharedWorkspace] openURL:url];
            return;
        }
    }
}
- (BOOL)applicationShouldHandleReopen:(NSApplication *)sender hasVisibleWindows:(BOOL)flag {
    [self openViewer:nil];
    return YES;
}
- (void)applicationWillTerminate:(NSNotification *)notification {
    self.quitting = YES;
    if (self.server.running) {
        [self.server terminate];
        for (int attempts = 0; attempts < 40 && self.server.running; attempts++) usleep(50000);
        if (self.server.running) kill(self.server.processIdentifier, SIGKILL);
    }
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc == 2 && strcmp(argv[1], "--check") == 0) {
            NSString *binary = [[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:@"reportlens"];
            return [[NSFileManager defaultManager] isExecutableFileAtPath:binary] ? 0 : 1;
        }
        NSApplication *app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        ReportLensLauncher *delegate = [[ReportLensLauncher alloc] init];
        app.delegate = delegate;
        NSMenu *menu = [[NSMenu alloc] init];
        NSMenuItem *item = [[NSMenuItem alloc] init];
        [menu addItem:item];
        NSMenu *applicationMenu = [[NSMenu alloc] initWithTitle:@"ReportLens"];
        NSMenuItem *open = [[NSMenuItem alloc] initWithTitle:@"Open ReportLens in Browser" action:@selector(openViewer:) keyEquivalent:@"o"];
        open.target = delegate;
        [applicationMenu addItem:open];
        [applicationMenu addItem:[NSMenuItem separatorItem]];
        [applicationMenu addItemWithTitle:@"Quit ReportLens" action:@selector(terminate:) keyEquivalent:@"q"];
        item.submenu = applicationMenu;
        app.mainMenu = menu;
        [app run];
    }
    return 0;
}
