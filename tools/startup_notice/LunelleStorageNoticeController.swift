// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit

/// This offline diagnostic is the root of a real UIWindowScene, never a pre-scene alert.
@MainActor
final class LunelleStorageNoticeController: UIViewController {
    override func loadView() {
        let root = UIView()
        root.backgroundColor = .systemBackground
        let russian = Locale.preferredLanguages.first?.lowercased().hasPrefix("ru") == true
        let heading = UILabel()
        heading.text = russian ? "Lunelle не может открыть локальные данные" : "Lunelle can’t open local data"
        heading.accessibilityTraits.insert(.header)
        heading.font = .preferredFont(forTextStyle: .title1)
        let body = UILabel()
        body.text = russian
            ? "Разблокируйте iPhone, закройте Lunelle и откройте снова. Если это произошло после переподписания, проверьте команду подписи и доступ к прежней группе приложения (App Group). Не удаляйте Lunelle: это может удалить локальные данные."
            : "Unlock your iPhone, quit Lunelle and open it again. If you recently re-signed the app, check the signing team and access to the same App Group. Don’t delete Lunelle: that could erase local data."
        body.font = .preferredFont(forTextStyle: .body)
        for label in [heading, body] {
            label.isAccessibilityElement = true
            label.textColor = .label
            label.numberOfLines = 0
            label.adjustsFontForContentSizeCategory = true
        }
        let scroll = UIScrollView()
        let content = UIStackView(arrangedSubviews: [heading, body])
        content.axis = .vertical
        content.spacing = 16
        scroll.translatesAutoresizingMaskIntoConstraints = false
        content.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(scroll)
        scroll.addSubview(content)
        let safe = root.safeAreaLayoutGuide
        let frame = scroll.frameLayoutGuide
        let layout = scroll.contentLayoutGuide
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: safe.topAnchor),
            scroll.bottomAnchor.constraint(equalTo: safe.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            content.topAnchor.constraint(equalTo: layout.topAnchor, constant: 32),
            content.bottomAnchor.constraint(equalTo: layout.bottomAnchor, constant: -32),
            content.leadingAnchor.constraint(equalTo: layout.leadingAnchor, constant: 24),
            content.trailingAnchor.constraint(equalTo: layout.trailingAnchor, constant: -24),
            layout.widthAnchor.constraint(equalTo: frame.widthAnchor)
        ])
        self.view = root
    }
}
