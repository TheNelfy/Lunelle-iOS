// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit
import Display

/// The cover belongs to one scene, never requests focus and never snapshots the underlying UI.
@MainActor final class LunellePrivacyCover {
    private(set) var window: UIWindow?

    func show(in scene: UIWindowScene) {
        guard LunellePrivacy.isEnabled(.shield), self.window == nil else { return }
        let controller = UIViewController()
        controller.view.backgroundColor = .systemGroupedBackground
        controller.view.isOpaque = true
        let image = UIImageView(image: UIImage(named: "LunelleRoastPreview"))
        image.isAccessibilityElement = false
        image.layer.cornerRadius = 19
        image.layer.cornerCurve = .continuous
        image.clipsToBounds = true
        let name = UILabel()
        name.font = .preferredFont(forTextStyle: .headline)
        name.adjustsFontForContentSizeCategory = true
        name.textColor = .label
        name.textAlignment = .center
        name.numberOfLines = 0
        name.text = "Lunelle Codex"
        let stack = UIStackView(arrangedSubviews: [image, name])
        stack.axis = .vertical
        stack.alignment = .center
        stack.spacing = 14
        stack.translatesAutoresizingMaskIntoConstraints = false
        controller.view.addSubview(stack)
        let guide = controller.view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            stack.centerXAnchor.constraint(equalTo: guide.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: guide.centerYAnchor),
            stack.widthAnchor.constraint(lessThanOrEqualTo: guide.widthAnchor, constant: -32),
            image.widthAnchor.constraint(equalToConstant: 84),
            image.heightAnchor.constraint(equalTo: image.widthAnchor)
        ])
        let cover = UIWindow(windowScene: scene)
        cover.rootViewController = controller
        cover.windowLevel = UIWindow.Level(rawValue: UIWindow.Level.alert.rawValue + 1)
        cover.backgroundColor = .systemGroupedBackground
        cover.isOpaque = true
        cover.isUserInteractionEnabled = false
        self.window = cover
        cover.isHidden = false
        cover.layoutIfNeeded()
    }

    func hide() {
        self.window?.isHidden = true
        self.window = nil
    }
}
