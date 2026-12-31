// Device-local application config, never an authorization/session record.
// The access group is resolved by Telegram's existing app-ID prefix helper.
static NSDictionary *lunelleCachedApplicationPair;
static BOOL lunelleLaunchDecided, lunelleIsSetupLaunch;
static NSString *const lunelleCorrectionKey = @"Lunelle.PrivateAPI.ConfigureOnNextLaunch.v1";
// PURE POLICY BEGIN
static int lunelleResolvedLaunchState(bool groupAvailable, int request, int storageState) {
    if (!groupAvailable) return 3;
    if (request != 0 && request != 1) return 2;
    if (storageState != 0 && storageState != 1) return 2;
    return storageState == 0 && request == 1 ? 4 : storageState;
}
static bool lunelleSaveAllowed(bool launchDecided, bool setupLaunch, bool replacing, int currentState) {
    return launchDecided && setupLaunch && currentState == (replacing ? 4 : 1);
}
// PURE POLICY END
+ (BOOL)lunellePairValid:(id)apiId hash:(id)hash {
    if (![apiId isKindOfClass:NSString.class] || ![hash isKindOfClass:NSString.class]) return NO;
    NSString *number = apiId, *hex = hash;
    if (number.length == 0 || number.length > 10 || hex.length != 32) return NO;
    NSCharacterSet *digits = [NSCharacterSet characterSetWithCharactersInString:@"0123456789"];
    NSCharacterSet *alphabet = [NSCharacterSet characterSetWithCharactersInString:@"0123456789abcdefABCDEF"];
    if ([number rangeOfCharacterFromSet:digits.invertedSet].location != NSNotFound ||
        [hex rangeOfCharacterFromSet:alphabet.invertedSet].location != NSNotFound ||
        [hex isEqualToString:@"00000000000000000000000000000000"]) return NO;
    return number.longLongValue > 0 && number.longLongValue <= INT32_MAX;
}
+ (NSInteger)lunelleCorrectionRequest {
    // Read only the own app domain. Ignore launch arguments and volatile domains.
    NSString *bundle = NSBundle.mainBundle.bundleIdentifier;
    if (!bundle.length) return -1;
    id raw = [[NSUserDefaults.standardUserDefaults persistentDomainForName:bundle] objectForKey:lunelleCorrectionKey];
    if (!raw) return 0;
    if (![raw isKindOfClass:NSNumber.class] || CFGetTypeID((__bridge CFTypeRef)raw) != CFBooleanGetTypeID()) return -1;
    return [raw boolValue] ? 1 : 0;
}
+ (NSMutableDictionary *)lunelleApplicationQuery {
    NSString *bundle = NSBundle.mainBundle.bundleIdentifier;
    if (!bundle.length || [NSBundle.mainBundle.bundlePath.pathExtension isEqualToString:@"appex"]) return nil;
    NSString *group = [self keychainAccessGroupForBaseAppBundleId:bundle];
    if (!group.length || [group hasPrefix:@"group."] || ![group hasSuffix:[@"." stringByAppendingString:bundle]]) return nil;
    return [@{
        (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
        (__bridge id)kSecAttrService: [bundle stringByAppendingString:@".lunelle.api-config.v1"],
        (__bridge id)kSecAttrAccount: @"owner-application",
        (__bridge id)kSecAttrAccessGroup: group,
        (__bridge id)kSecAttrSynchronizable: @NO
    } mutableCopy];
}
+ (NSDictionary *)lunelleApplicationPair:(NSInteger *)state {
    @synchronized (self) {
        if (lunelleCachedApplicationPair) { *state = 0; return lunelleCachedApplicationPair; }
        NSMutableDictionary *q = [self lunelleApplicationQuery];
        *state = 2;
        if (!q) return nil;
        q[(__bridge id)kSecReturnData] = @YES;
        q[(__bridge id)kSecMatchLimit] = (__bridge id)kSecMatchLimitOne;
        CFTypeRef result = NULL;
        OSStatus status = SecItemCopyMatching((__bridge CFDictionaryRef)q, &result);
        if (status == errSecItemNotFound) { *state = 1; return nil; }
        if (status != errSecSuccess || !result) return nil;
        id raw = CFBridgingRelease(result);
        if (![raw isKindOfClass:NSData.class] || [(NSData *)raw length] > 256) return nil;
        id o = [NSJSONSerialization JSONObjectWithData:raw options:0 error:NULL];
        if (![o isKindOfClass:NSDictionary.class] || [(NSDictionary *)o count] != 2 ||
            ![self lunellePairValid:o[@"id"] hash:o[@"hash"]]) return nil;
        *state = 0; lunelleCachedApplicationPair = o; return o;
    }
}
// 0: valid; 1: missing; 2: unavailable/locked/invalid; 3: group unavailable;
// 4: valid existing item and explicit Settings correction flag.
+ (NSInteger)lunellePersonalLaunchState {
    NSString *bundle = NSBundle.mainBundle.bundleIdentifier;
    if (!bundle.length || ![[NSFileManager defaultManager] containerURLForSecurityApplicationGroupIdentifier:
                            [@"group." stringByAppendingString:bundle]]) return 3;
    NSInteger request = [self lunelleCorrectionRequest];
    if (request < 0) return 2;
    NSInteger state = 2; [self lunelleApplicationPair:&state];
    return lunelleResolvedLaunchState(true, (int)request, (int)state);
}
+ (BOOL)lunelleShouldUseTelegramAtLaunch {
    @synchronized (self) {
        if (!lunelleLaunchDecided) {
            lunelleIsSetupLaunch = [self lunellePersonalLaunchState] != 0;
            lunelleLaunchDecided = YES;
        }
        return !lunelleIsSetupLaunch;
    }
}
+ (BOOL)lunellePersonalSaveId:(NSString *)apiId hash:(NSString *)hash replacing:(BOOL)replacing {
    @synchronized (self) {
        if (!lunelleLaunchDecided || !lunelleIsSetupLaunch || ![self lunellePairValid:apiId hash:hash]) return NO;
        // Force a current protected-item read; never update when storage is locked
        // or the exact expected item is absent or unreadable.
        lunelleCachedApplicationPair = nil;
        NSInteger state = [self lunellePersonalLaunchState];
        if (!lunelleSaveAllowed(lunelleLaunchDecided, lunelleIsSetupLaunch, replacing, (int)state)) return NO;
        NSMutableDictionary *q = [self lunelleApplicationQuery];
        if (!q) return NO;
        NSData *value = [NSJSONSerialization dataWithJSONObject:@{@"id":apiId, @"hash":hash} options:0 error:NULL];
        if (!value) return NO;
        OSStatus status;
        if (replacing) {
            // Only the item's payload changes. No other Keychain item or file
            // can match this class/service/account/access-group tuple.
            NSDictionary *attributes = @{(__bridge id)kSecValueData: value};
            status = SecItemUpdate((__bridge CFDictionaryRef)q, (__bridge CFDictionaryRef)attributes);
        } else {
            q[(__bridge id)kSecAttrAccessible] = (__bridge id)kSecAttrAccessibleWhenUnlockedThisDeviceOnly;
            q[(__bridge id)kSecValueData] = value;
            status = SecItemAdd((__bridge CFDictionaryRef)q, NULL);
        }
        lunelleCachedApplicationPair = nil;
        return status == errSecSuccess;
    }
}
