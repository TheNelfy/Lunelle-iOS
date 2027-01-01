import UIKit
import Display

/// Exclusively for Telegram's main application scene, not widgets or notification extensions.
/// An opaque native window is shown on *both* the phone and its recording, not excluded by DRM.
@MainActor
final class LunelleStreamerShield: NSObject {
    private weak var source: UIWindow?
    private var cover: UIWindow?
    private var sceneActive = false
    private var savedAccessibilityState: Bool?
    private var stopCaptureObservation: (() -> Void)?

    func attach(to window: UIWindow?) {
        if let window, self.source === window, self.cover?.windowScene === window.windowScene {
            self.refresh()
            return
        }

        self.restoreAccessibility()
        self.cover?.isHidden = true
        self.cover = nil
        self.stopCaptureObservation?()
        self.stopCaptureObservation = nil
        NotificationCenter.default.removeObserver(self)
        self.source = window
        guard let window, let scene = window.windowScene else { return }
        self.sceneActive = scene.activationState == .foregroundActive

        let cover = UIWindow(windowScene: scene)
        cover.isHidden = true
        cover.frame = scene.coordinateSpace.bounds
        cover.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        cover.windowLevel = UIWindow.Level(rawValue: UIWindow.Level.alert.rawValue + 1)
        cover.backgroundColor = .black
        cover.isOpaque = true
        cover.accessibilityViewIsModal = true
        cover.rootViewController = LunelleStreamerCoverController()
        self.cover = cover

        NotificationCenter.default.addObserver(self, selector: #selector(self.privacyChanged(_:)), name: LunelleStreamerPreferences.changed, object: nil)
        if #available(iOS 17.0, *) {
            let registration = window.registerForTraitChanges([UITraitSceneCaptureState.self]) { [weak self] (_: UIWindow, _: UITraitCollection) in
                self?.refresh()
            }
            self.stopCaptureObservation = { [weak window] in
                window?.unregisterForTraitChanges(registration)
            }
        } else {
            NotificationCenter.default.addObserver(self, selector: #selector(self.privacyChanged(_:)), name: UIScreen.capturedDidChangeNotification, object: scene.screen)
        }
        self.refresh()
    }

    func setSceneActive(_ active: Bool) {
        self.sceneActive = active
        self.refresh()
    }

    private func restoreAccessibility() {
        if let previous = self.savedAccessibilityState {
            self.source?.accessibilityElementsHidden = previous
            self.savedAccessibilityState = nil
        }
    }

    @objc private func privacyChanged(_ notification: Notification) {
        self.refresh()
    }

    private func refresh() {
        guard let source = self.source, let scene = source.windowScene, let cover = self.cover else { return }
        let captured: Bool
        if #available(iOS 17.0, *) {
            captured = source.traitCollection.sceneCaptureState == .active
        } else {
            captured = scene.screen.isCaptured
        }
        let hide = LunelleStreamerPreferences.shouldCover(enabled: LunelleStreamerPreferences.enabled, sceneActive: self.sceneActive, captured: captured)
        if hide {
            if self.savedAccessibilityState == nil {
                self.savedAccessibilityState = source.accessibilityElementsHidden
            }
            source.accessibilityElementsHidden = true
            // Close suggestions/keyboard owned by the OS; leave the text draft intact.
            if cover.isHidden {
                source.endEditing(true)
                cover.isHidden = false
                cover.rootViewController?.view.layoutIfNeeded()
            }
        } else {
            cover.isHidden = true
            self.restoreAccessibility()
        }
    }
}

@MainActor
private final class LunelleStreamerCoverController: UIViewController {
    override func loadView() {
        let canvas = UIView()
        canvas.backgroundColor = .black
        canvas.accessibilityViewIsModal = true
        let ru = Locale.preferredLanguages.first?.lowercased().hasPrefix("ru") == true
        let label = UILabel()
        label.text = ru ? "Lunelle\n\nСодержимое скрыто" : "Lunelle\n\nContent hidden"
        label.textColor = .white
        label.numberOfLines = 0
        label.textAlignment = .center
        label.font = .preferredFont(forTextStyle: .headline)
        label.adjustsFontForContentSizeCategory = true
        label.translatesAutoresizingMaskIntoConstraints = false
        canvas.addSubview(label)
        NSLayoutConstraint.activate([
            label.leadingAnchor.constraint(equalTo: canvas.safeAreaLayoutGuide.leadingAnchor, constant: 20),
            label.trailingAnchor.constraint(equalTo: canvas.safeAreaLayoutGuide.trailingAnchor, constant: -20),
            label.centerYAnchor.constraint(equalTo: canvas.centerYAnchor)
        ])
        self.view = canvas
    }

    override var prefersStatusBarHidden: Bool { return true }
}
