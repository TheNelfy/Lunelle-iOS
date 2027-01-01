import Foundation
import UIKit
import SwiftSignalKit
import TelegramCore
import AccountContext
import SettingsUI

/// A manual read-only viewer. It owns exactly one request; leaving it disposes the subscription.
@available(iOS 13.0, *)
final class LunelleQuickTranslationScreen: UIViewController {
    private let context: AccountContext
    private let id: EngineMessage.Id
    private let target: LunelleQuickTranslationTarget
    private let ru: Bool
    private let task = MetaDisposable()
    private let textView = UITextView()
    private let spinner = UIActivityIndicatorView(style: .medium)

    init(context: AccountContext, id: EngineMessage.Id, target: LunelleQuickTranslationTarget, russian: Bool) {
        self.context = context
        self.id = id
        self.target = target
        self.ru = russian
        super.init(nibName: nil, bundle: nil)
    }
    required init?(coder: NSCoder) { return nil }
    deinit { task.dispose() }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = (ru ? "Перевод · " : "Translation · ") + target.title(russian: ru)
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(close))
        view.backgroundColor = .systemBackground
        textView.isEditable = false
        textView.isSelectable = false
        textView.adjustsFontForContentSizeCategory = true
        textView.font = .preferredFont(forTextStyle: .body)
        textView.textColor = .label
        textView.backgroundColor = .clear
        textView.textContainerInset = UIEdgeInsets(top: 18, left: 16, bottom: 18, right: 16)
        textView.translatesAutoresizingMaskIntoConstraints = false
        spinner.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(textView)
        view.addSubview(spinner)
        NSLayoutConstraint.activate([
            textView.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            textView.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor),
            textView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            textView.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            spinner.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            spinner.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        ])
        spinner.accessibilityLabel = ru ? "Идёт перевод" : "Translating"
        spinner.startAnimating()
        // Server-advertised Telegram route only. No source text, no raw fallback, no disallowed chats.
        guard case .enabled = TranslationConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 }).manual,
              id.namespace == Namespaces.Message.Cloud, id.peerId.namespace != Namespaces.Peer.SecretChat, target != .off else {
            finish(nil)
            return
        }
        let request = context.engine.messages.translate(text: "", toLang: target.rawValue, messageId: id)
        task.set((request
            |> timeout(18.0, queue: .mainQueue(), alternate: .fail(.generic))
            |> deliverOnMainQueue).start(next: { [weak self] result in
                self?.finish(result?.0)
            }, error: { [weak self] error in
                guard let self else { return }
                switch error {
                case .limitExceeded:
                    self.finish(self.ru ? "Telegram ограничил частоту запросов. Попробуйте позже." : "Telegram rate-limited this request. Try again later.")
                case .invalidMessageId:
                    self.finish(self.ru ? "Сообщение больше недоступно." : "This message is no longer available.")
                default:
                    self.finish(nil)
                }
            }))
    }

    private func finish(_ value: String?) {
        spinner.stopAnimating()
        if let value, !value.isEmpty { textView.text = value }
        else { textView.text = ru ? "Telegram не вернул перевод. Сторонний сервис не использовался." : "Telegram returned no translation. No fallback service was used." }
        UIAccessibility.post(notification: .layoutChanged, argument: textView)
    }
    @objc private func close() {
        task.dispose()
        dismiss(animated: true)
    }
    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        if isBeingDismissed || navigationController?.isBeingDismissed == true { task.dispose() }
    }
}
