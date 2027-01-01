// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit

/// This offline diagnostic is the root of a real UIWindowScene, never a pre-scene alert.
@MainActor
final class LunelleStorageNoticeController: UIViewController {
    private let failure: LunelleStartupFailure

    init(failure: LunelleStartupFailure) {
        self.failure = failure
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) { return nil }

    override func loadView() {
        let root = UIView()
        root.backgroundColor = .systemBackground
        let russian = Locale.preferredLanguages.first?.lowercased().hasPrefix("ru") == true
        let heading = UILabel()
        heading.text = russian ? "Lunelle не может открыть локальные данные" : "Lunelle can’t open local data"
        heading.accessibilityTraits.insert(.header)
        heading.font = .preferredFont(forTextStyle: .title1)
        let body = UILabel()
        let explanation: String
        switch self.failure {
        case .unavailableAppGroup:
            explanation = russian ? "iOS не предоставила контейнер приложения (App Group)." : "iOS did not provide the app's App Group container."
        case .protectionConfiguration:
            explanation = russian ? "Не удалось настроить штатную защиту данных приложения." : "The app's native data protection could not be configured."
        }
        let recovery = russian
            ? "Разблокируйте iPhone, закройте Lunelle и откройте снова. Проверьте прежнюю команду подписи. Не удаляйте приложение: это может удалить локальные данные."
            : "Unlock your iPhone, quit Lunelle and open it again. Check the original signing team. Don’t delete the app: that could erase local data."
        body.text = "\(self.failure.rawValue) — \(explanation)\n\n\(recovery)"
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
