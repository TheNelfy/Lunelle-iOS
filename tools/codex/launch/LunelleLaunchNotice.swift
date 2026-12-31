// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit

/// A scene attaches after didFinishLaunching. Presenting an alert before that
/// point can leave an empty window, so use a visible, accessible root instead.
final class LunelleLaunchNotice: UIViewController {
    private let storageFailed: Bool

    init(storageFailed: Bool) {
        self.storageFailed = storageFailed
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { return nil }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.view.backgroundColor = .systemGroupedBackground
        let ru = Locale.preferredLanguages.first?.lowercased().hasPrefix("ru") == true
        let icon = UIImageView(image: UIImage(named: "LunelleRoastPreview"))
        icon.layer.cornerRadius = 19.0
        icon.layer.cornerCurve = .continuous
        icon.clipsToBounds = true
        icon.widthAnchor.constraint(equalToConstant: 84).isActive = true
        icon.heightAnchor.constraint(equalToConstant: 84).isActive = true
        let title = UILabel()
        title.font = .preferredFont(forTextStyle: .title1)
        title.adjustsFontForContentSizeCategory = true
        title.text = "Lunelle Codex"
        title.accessibilityTraits = .header
        let detail = UILabel()
        detail.font = .preferredFont(forTextStyle: .body)
        detail.adjustsFontForContentSizeCategory = true
        detail.textColor = .secondaryLabel
        if self.storageFailed {
            detail.text = ru
                ? "Хранилище недоступно. Разблокируйте iPhone и откройте приложение снова. Если вы обновили подпись, проверьте команду и группу приложения. Не удаляйте приложение, чтобы сохранить данные."
                : "Storage is unavailable. Unlock your iPhone and reopen the app. If you renewed the signature, check the signing team and App Group. Keep the app installed to preserve your data."
        } else {
            detail.text = ru
                ? "Это диагностическая сборка без подключения к Telegram. Для входа нужна сборка из защищённого окружения Lunelle Codex."
                : "This diagnostic build does not connect to Telegram. Sign-in requires a build from the protected Lunelle Codex environment."
        }
        for label in [title, detail] {
            label.numberOfLines = 0
            label.textAlignment = .center
        }
        let scroll = UIScrollView()
        let stack = UIStackView(arrangedSubviews: [icon, title, detail])
        stack.alignment = .center
        stack.axis = .vertical
        stack.spacing = 18
        for item in [scroll, stack] as [UIView] { item.translatesAutoresizingMaskIntoConstraints = false }
        self.view.addSubview(scroll)
        scroll.addSubview(stack)
        let safe = self.view.safeAreaLayoutGuide
        let center = stack.centerYAnchor.constraint(equalTo: scroll.frameLayoutGuide.centerYAnchor)
        center.priority = .defaultHigh
        NSLayoutConstraint.activate([
            scroll.leftAnchor.constraint(equalTo: safe.leftAnchor),
            scroll.rightAnchor.constraint(equalTo: safe.rightAnchor),
            scroll.topAnchor.constraint(equalTo: safe.topAnchor),
            scroll.bottomAnchor.constraint(equalTo: safe.bottomAnchor),
            stack.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -56),
            stack.centerXAnchor.constraint(equalTo: scroll.frameLayoutGuide.centerXAnchor),
            stack.topAnchor.constraint(greaterThanOrEqualTo: scroll.contentLayoutGuide.topAnchor, constant: 24),
            stack.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor, constant: -24),
            scroll.contentLayoutGuide.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor),
            center
        ])
    }
}
