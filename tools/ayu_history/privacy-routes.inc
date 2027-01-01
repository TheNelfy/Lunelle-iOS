// Reuse the native signed-in account editor and the same inputs as Telegram's
// main Privacy screen (the upstream search shortcut omits global settings).
enum LunellePrivacyRoute: Equatable {
    case lastSeen
    case readTime
    case phoneNumber
}

func lunelleOpenPrivacy(context: AccountContext, route: LunellePrivacyRoute, push: @escaping (ViewController) -> Void) -> Disposable {
    return (context.engine.privacy.requestAccountPrivacySettings()
    |> take(1)
    |> deliverOnMainQueue).start(next: { info in
        switch route {
        case .lastSeen, .readTime:
            push(selectivePrivacySettingsController(context: context, kind: .presence, current: info.presence, globalSettings: info.globalSettings, focusOnItemTag: route == .readTime ? .lastSeenHideReadTime : nil, updated: { _, _, _, _ in }))
        case .phoneNumber:
            push(selectivePrivacySettingsController(context: context, kind: .phoneNumber, current: info.phoneNumber, phoneDiscoveryEnabled: info.phoneDiscoveryEnabled, updated: { _, _, _, _ in }))
        }
    })
}
