// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit
import QuickLook
import AVKit
import AVFoundation
import TelegramCore

final class LunelleHistoryViewController: UITableViewController, UISearchResultsUpdating, QLPreviewControllerDataSource {
    private let store: LunelleHistoryStore
    private let peer: Int64?
    private let russian: Bool
    private let voice: (URL) -> UIViewController
    private let toggle = UISwitch()
    private let search = UISearchController(searchResultsController: nil)
    private var all: [LunelleDeletedMessage] = []
    private var visible: [LunelleDeletedMessage] = []
    private var failed = false
    private var loading = true
    var focus: UUID?
    private var appeared = false
    private var preview: NSURL?
    private weak var playing: AVPlayer?

    init(store: LunelleHistoryStore, peer: Int64?, russian: Bool, voice: @escaping (URL) -> UIViewController) {
        self.store = store
        self.peer = peer
        self.russian = russian
        self.voice = voice
        super.init(style: .insetGrouped)
    }
    required init?(coder: NSCoder) { return nil }

    private func tr(_ ru: String, _ en: String) -> String { self.russian ? ru : en }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.title = tr("История удалений", "Deletion history")
        self.navigationItem.leftBarButtonItem = UIBarButtonItem(barButtonSystemItem: .close, target: self, action: #selector(closePanel))
        self.navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .trash, target: self, action: #selector(clearHistory))
        self.navigationItem.rightBarButtonItem?.accessibilityLabel = tr("Очистить историю", "Clear history")
        self.navigationItem.rightBarButtonItem?.isEnabled = false
        self.search.obscuresBackgroundDuringPresentation = false
        self.search.searchResultsUpdater = self
        self.search.searchBar.placeholder = tr("Текст, имя или чат", "Text, name or chat")
        self.navigationItem.searchController = self.search
        self.navigationItem.hidesSearchBarWhenScrolling = false
        self.definesPresentationContext = true
        self.tableView.keyboardDismissMode = .onDrag
        self.tableView.estimatedRowHeight = 104
        self.tableView.rowHeight = UITableView.automaticDimension
        self.tableView.separatorStyle = .none
        self.tableView.register(LunelleHistoryBubble.self, forCellReuseIdentifier: "bubble")
        self.toggle.accessibilityIdentifier = "lunelle.history.enabled"
        self.toggle.addTarget(self, action: #selector(toggleChanged), for: .valueChanged)
        NotificationCenter.default.addObserver(self, selector: #selector(refresh), name: LunelleHistoryStore.changed, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(background), name: UIApplication.didEnterBackgroundNotification, object: nil)
        self.refresh()
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        self.appeared = true
        self.showFocusedItem()
    }

    private func showFocusedItem() {
        guard self.appeared, let focus = self.focus, !self.loading else { return }
        self.focus = nil
        guard let index = self.visible.firstIndex(where: { $0.id == focus }) else { return }
        let path = IndexPath(row: index, section: 1)
        self.tableView.scrollToRow(at: path, at: .middle, animated: false)
        if self.visible[index].hasMedia {
            self.tableView(self.tableView, didSelectRowAt: path)
        }
    }

    @objc private func closePanel() {
        self.navigationController?.dismiss(animated: true)
    }
    @objc private func background() {
        self.playing?.pause()
        self.all = []
        self.visible = []
        self.tableView.reloadData()
        self.navigationController?.presentingViewController?.dismiss(animated: false)
    }

    @objc private func refresh() {
        self.toggle.isOn = self.store.enabled
        self.store.entries(peer: self.peer) { [weak self] rows in
            guard let self, UIApplication.shared.applicationState != .background else { return }
            self.loading = false
            self.failed = rows == nil
            self.all = rows ?? []
            self.navigationItem.rightBarButtonItem?.isEnabled = !self.all.isEmpty || (self.failed && self.peer == nil)
            self.updateSearchResults(for: self.search)
            self.showFocusedItem()
        }
    }

    func updateSearchResults(for searchController: UISearchController) {
        let text = (searchController.searchBar.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        self.visible = text.isEmpty ? self.all : self.all.filter { item in
            [item.chat, item.author, item.text].contains { $0.localizedCaseInsensitiveContains(text) }
        }
        self.tableView.reloadData()
    }

    private func alert(_ text: String) {
        let notice = UIAlertController(title: self.title, message: text, preferredStyle: .alert)
        notice.addAction(UIAlertAction(title: "OK", style: .default))
        self.present(notice, animated: true)
    }

    private func consent(_ title: String, _ detail: String, destructive: Bool, action: @escaping () -> Void) {
        let sheet = UIAlertController(title: title, message: detail, preferredStyle: .alert)
        sheet.addAction(UIAlertAction(title: tr("Отмена", "Cancel"), style: .cancel))
        sheet.addAction(UIAlertAction(title: destructive ? tr("Удалить", "Delete") : tr("Включить", "Enable"),
                                      style: destructive ? .destructive : .default) { _ in action() })
        self.present(sheet, animated: true)
    }

    @objc private func toggleChanged() {
        let enabled = self.toggle.isOn
        self.toggle.setOn(!enabled, animated: false)
        let update = { [weak self] in
            guard let self else { return }
            self.toggle.isEnabled = false
            self.store.setEnabled(enabled) { [weak self] ok in
                guard let self else { return }
                self.toggle.isEnabled = true
                self.toggle.isOn = self.store.enabled
                if !ok { self.alert(self.tr("Проверьте свободное место и разблокировку устройства.", "Check storage and device lock status.")) }
            }
        }
        if enabled {
            self.consent(tr("Сохранять удалённые сообщения?", "Keep deleted messages?"),
                tr("Удалённые сообщения и уже скачанные файлы останутся на iPhone. Они будут видны прямо в чатах этого аккаунта с отметкой корзины. Секретные чаты, защищённые и исчезающие сообщения исключены. Отключение остановит запись. Удалить копии можно кнопкой корзины.",
                   "This iPhone will keep available deleted messages and downloaded files. They will appear with a trash icon in this account’s chats. Secret chats, protected and disappearing messages are excluded. Turning this off stops recording. Use the trash button to erase copies."), destructive: false, action: update)
        } else {
            update()
        }
    }

    private func remove(_ id: UUID?, completion: @escaping (Bool) -> Void) {
        self.store.remove(id: id, peer: self.peer) { [weak self] ok in
            completion(ok)
            guard let self, !ok else { return }
            self.alert(self.tr("Не удалось удалить локальные копии.", "Could not delete local copies."))
        }
    }

    @objc private func clearHistory() {
        self.consent(tr("Очистить историю?", "Clear history?"),
            self.peer == nil
            ? tr("Будут удалены все записи и вложения этого аккаунта, включая скрытые поиском.", "Erase all entries and media for this account, including entries hidden by search.")
            : tr("Будут удалены все записи и вложения этого чата, включая скрытые поиском.", "Erase all entries and media for this chat, including entries hidden by search."),
            destructive: true) { [weak self] in self?.remove(nil) { _ in } }
    }

    override func numberOfSections(in tableView: UITableView) -> Int { 2 }
    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        return section == 0 ? 1 : max(1, self.visible.count)
    }
    override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        if section == 0 { return nil }
        let title = self.peer == nil ? tr("Все чаты", "All chats") : tr("Этот чат", "This chat")
        return self.visible.isEmpty ? title : title + " · \(self.visible.count)"
    }
    override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard section == 0 else { return nil }
        if self.toggle.isOn {
            return tr("До 500 сообщений и 512 МБ вложений на аккаунт. Лимит файла 64 МБ. Сначала удаляются старые копии.",
                      "Up to 500 messages and 512 MB of media per account. File limit 64 MB. Oldest copies are removed first.")
        }
        return tr("Запись выключена. Уже сохранённые копии останутся до очистки истории.", "Recording is off. Existing copies stay until you clear history.")
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        if indexPath.section == 1, self.visible.indices.contains(indexPath.row) {
            let cell = tableView.dequeueReusableCell(withIdentifier: "bubble", for: indexPath) as! LunelleHistoryBubble
            let item = self.visible[indexPath.row]
            cell.configure(item, url: self.store.media(item), russian: self.russian, showChat: self.peer == nil) { [weak self] id in
                guard let self, let row = self.visible.firstIndex(where: { $0.id == id }) else { return }
                self.tableView(self.tableView, didSelectRowAt: IndexPath(row: row, section: 1))
            }
            return cell
        }
        let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
        cell.selectionStyle = .none
        var content = cell.defaultContentConfiguration()
        if indexPath.section == 0 {
            content.text = tr("Сохранять удаления", "Keep deleted messages")
            content.image = UIImage(systemName: "clock.arrow.circlepath")
            self.toggle.accessibilityLabel = content.text
            cell.accessoryView = self.toggle
        } else {
            content.textProperties.numberOfLines = 0
            if self.failed {
                content.text = tr("Не удалось прочитать историю. Нажмите для повтора.", "Cannot read history. Tap to retry.")
            } else if self.loading {
                content.text = tr("Загрузка…", "Loading…")
            } else if self.all.isEmpty {
                content.text = tr("Сохранённых удалений пока нет", "No saved deletions yet")
                content.secondaryText = tr("Здесь появятся сообщения, удалённые после включения истории, если они были доступны на устройстве.",
                                           "Messages available on this device and deleted after you enable history will appear here.")
            } else {
                content.text = tr("Ничего не найдено", "No results")
            }
            content.image = UIImage(systemName: self.failed ? "exclamationmark.circle" : "tray")
            content.secondaryTextProperties.color = .secondaryLabel
            content.secondaryTextProperties.numberOfLines = 0
        }
        cell.contentConfiguration = content
        return cell
    }

    override func tableView(_ tableView: UITableView, trailingSwipeActionsConfigurationForRowAt indexPath: IndexPath) -> UISwipeActionsConfiguration? {
        guard indexPath.section == 1, self.visible.indices.contains(indexPath.row) else { return nil }
        let id = self.visible[indexPath.row].id
        let deletion = UIContextualAction(style: .destructive, title: tr("Удалить", "Delete")) { [weak self] _, _, done in
            guard let self else { done(false); return }
            self.remove(id, completion: done)
        }
        deletion.image = UIImage(systemName: "trash")
        let actions = UISwipeActionsConfiguration(actions: [deletion])
        actions.performsFirstActionWithFullSwipe = false
        return actions
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        guard indexPath.section == 1 else { return }
        guard self.visible.indices.contains(indexPath.row) else { self.refresh(); return }
        let item = self.visible[indexPath.row]
        guard item.kind != .text else { return }
        guard let url = self.store.media(item), let format = item.format else {
            self.alert(tr("Полный файл недоступен на этом устройстве.", "The complete file is unavailable on this device."))
            return
        }
        switch format {
        case .mp3, .m4a, .mov, .mp4:
            let player = AVPlayer(url: url)
            let controller = AVPlayerViewController()
            controller.player = player
            self.playing = player
            self.present(controller, animated: true) { player.play() }
        case .ogg:
            self.navigationController?.pushViewController(self.voice(url), animated: true)
        default:
            guard QLPreviewController.canPreview(url as NSURL) else {
                self.alert(tr("Просмотр этого формата недоступен.", "This format cannot be previewed."))
                return
            }
            self.preview = url as NSURL
            let controller = QLPreviewController()
            controller.dataSource = self
            self.present(controller, animated: true)
        }
    }

    func numberOfPreviewItems(in controller: QLPreviewController) -> Int { self.preview == nil ? 0 : 1 }
    func previewController(_ controller: QLPreviewController, previewItemAt index: Int) -> QLPreviewItem {
        return self.preview!
    }
}
