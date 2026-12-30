import UIKit
import Display
import SettingsUI

enum LunelleIconSystem {
    static func set(_ name: String?, application: UIApplication, completion: @escaping (Bool) -> Void) {
        DispatchQueue.main.async {
            guard application.supportsAlternateIcons,
                  application.applicationState == .active,
                  LunelleAppearance.icons.contains(where: { $0.id == name }) else {
                completion(false)
                return
            }
            guard application.alternateIconName != name else { completion(true); return }
            application.setAlternateIconName(name) { error in
                DispatchQueue.main.async { completion(error == nil) }
            }
        }
    }
}

/// The public compile-only preview starts here, not in Telegram's Application or
/// AppDelegate. Keep the demo's only window strongly owned by its own scene.
@objc(LunelleOfflineAppDelegate) final class LunelleOfflineAppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: nil, sessionRole: session.role)
        if session.role == .windowApplication { config.delegateClass = LunelleOfflineSceneDelegate.self }
        return config
    }
}
@objc(LunelleOfflineSceneDelegate) final class LunelleOfflineSceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let app = UIApplication.shared
        let panel = LunelleAppearancePanel(russian: Locale.preferredLanguages.first?.hasPrefix("ru") == true, offline: true, supported: { app.supportsAlternateIcons }, currentIcon: { app.alternateIconName }, requestIcon: { name, done in
            LunelleIconSystem.set(name, application: app, completion: done)
        })
        let window = UIWindow(windowScene: scene)
        window.rootViewController = UINavigationController(rootViewController: panel)
        self.window = window
        window.makeKeyAndVisible()
    }
}
