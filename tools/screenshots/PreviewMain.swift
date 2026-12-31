// Screenshot-host entry point only; do not copy this into Lunelle production.
// The normal appearance route starts in the actual original AppDelegate.
// For --demo, a host wrapper delegates scene creation to the real scene and
// activates the actual DEMO navigation action, rather than mocking the view.
import UIKit
import SettingsUI

@objc(LunelleScreenshotSceneDelegate)
final class LunelleScreenshotSceneDelegate: UIResponder, UIWindowSceneDelegate {
    private let actual = LunelleOfflineSceneDelegate()
    var window: UIWindow? {
        get { actual.window }
        set { actual.window = newValue }
    }

    private func mark(_ state: String) {
        let path = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("lunelle-screenshot-ok")
        do { try Data(state.utf8).write(to: path, options: .atomic) }
        catch { fatalError("Could not write harness verification marker") }
    }

    private func find(_ view: UIView, id: String) -> UIView? {
        if view.accessibilityIdentifier == id { return view }
        for child in view.subviews {
            if let result = find(child, id: id) { return result }
        }
        return nil
    }

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        actual.scene(scene, willConnectTo: session, options: options)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
            guard let nav = self.window?.rootViewController as? UINavigationController,
                  let panel = nav.topViewController as? LunelleAppearancePanel else {
                fatalError("The actual offline appearance panel did not open")
            }
            panel.loadViewIfNeeded()
            guard ProcessInfo.processInfo.arguments.contains("--demo") else {
                self.mark("appearance")
                return
            }
            guard let button = panel.navigationItem.rightBarButtonItem,
                  button.accessibilityIdentifier == "lunelle.demo.open",
                  let action = button.action,
                  UIApplication.shared.sendAction(action, to: button.target, from: button, for: nil),
                  let demo = nav.topViewController as? LunelleDemoController else {
                fatalError("The real DEMO navigation action did not open its controller")
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                guard demo.isViewLoaded,
                      let banner = self.find(demo.view,id:"lunelle.demo.banner") as? UILabel,
                      banner.text?.contains("DEMO") == true,
                      banner.window != nil,
                      let art = self.find(demo.view,id:"lunelle.demo.art"),
                      art.accessibilityLabel?.contains("DEMO") == true else {
                    fatalError("Visible demo banner/art labeling missing")
                }
                if ProcessInfo.processInfo.arguments.contains("--bloom") {
                    guard let plant = self.find(demo.view,id:"lunelle.demo.plant") as? UIButton else {
                        fatalError("Actual native plant action is missing")
                    }
                    plant.sendActions(for: .touchUpInside)
                    guard let caption = self.find(demo.view,id:"lunelle.demo.scene") as? UILabel,
                          caption.text?.contains("DEMO") == true,
                          caption.text?.contains("Nothing was sent.") == true || caption.text?.contains("Ничего не отправлено.") == true else {
                        fatalError("Actual native bloom caption did not change")
                    }
                    self.mark("bloom")
                } else {
                    self.mark("demo")
                }
            }
        }
    }
}

@objc(LunelleScreenshotAppDelegate)
final class LunelleScreenshotAppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: nil, sessionRole: session.role)
        if session.role == .windowApplication { config.delegateClass = LunelleScreenshotSceneDelegate.self }
        return config
    }
}
UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(LunelleScreenshotAppDelegate.self))
