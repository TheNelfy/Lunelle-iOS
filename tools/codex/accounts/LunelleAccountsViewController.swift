// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit

struct LunelleBackupRow: Equatable {
    let key: Int64
    let userId: Int64
    let title: String
    let savedAt: Date
    var active: Bool
    var migratable = false
}

enum LunelleAccountOperation: Equatable {
    case inspect, save, saveForMigration, restore(Int64?), delete(Int64?)

    var isSave: Bool { self == .save || self == .saveForMigration }
}

final class LunelleAccountsViewController: UITableViewController {
    let russian: Bool
    let atLogin: Bool
    var perform: ((LunelleAccountOperation) -> Void)?
    private var rows: [LunelleBackupRow] = []
    private var busy = false
    var invalidCount = 0
    private var activeIds: Set<Int64>?
    var cancelObservation: (() -> Void)?
    deinit { self.cancelObservation?() }

    func activeChanged(_ ids: Set<Int64>) {
        self.activeIds = ids
        guard self.unlocked, !self.busy else { return }
        for i in self.rows.indices { self.rows[i].active = ids.contains(self.rows[i].key) }
        self.tableView.reloadData()
    }
    private var unlocked = false
    private var message: String?
    private let spinner = UIActivityIndicatorView(style: .medium)

    init(russian: Bool, atLogin: Bool) {
        self.russian = russian
        self.atLogin = atLogin
        super.init(style: .insetGrouped)
        self.title = tr("Копии аккаунтов", "Accounts Backup")
    }
    required init?(coder: NSCoder) { return nil }

    func tr(_ ru: String, _ en: String) -> String { self.russian ? ru : en }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closePanel))
        self.tableView.rowHeight = UITableView.automaticDimension
        self.tableView.estimatedRowHeight = 64
        self.tableView.accessibilityIdentifier = "lunelle.accounts"
        NotificationCenter.default.addObserver(self, selector: #selector(lockPanel), name: UIApplication.didEnterBackgroundNotification, object: nil)
    }

    @objc private func closePanel() { self.dismiss(animated: true) }

    @objc private func lockPanel() {
        self.rows = []
        self.invalidCount = 0
        self.presentedViewController?.dismiss(animated: false)
        self.unlocked = false
        self.message = nil
        self.tableView.reloadData()
    }

    func finish(rows: [LunelleBackupRow]?, message: String?) {
        self.busy = false
        self.navigationController?.isModalInPresentation = false
        self.navigationItem.rightBarButtonItem?.isEnabled = true
        self.navigationItem.leftBarButtonItem = nil
        self.spinner.stopAnimating()
        self.tableView.isUserInteractionEnabled = true
        if UIApplication.shared.applicationState == .background {
            self.lockPanel()
            return
        }
        if let rows {
            self.rows = rows.sorted { $0.savedAt > $1.savedAt }
            if let ids = self.activeIds {
                for i in self.rows.indices { self.rows[i].active = ids.contains(self.rows[i].key) }
            }
            self.unlocked = true
        }
        self.message = message
        self.tableView.reloadData()
        if let message { UIAccessibility.post(notification: .announcement, argument: message) }
    }

    private var actions: [LunelleAccountOperation] {
        var result: [LunelleAccountOperation] = self.atLogin ? [] : [.save]
        if self.unlocked {
            if self.rows.contains(where: { !$0.active }) { result.append(.restore(nil)) }
            result.append(.inspect)
            if !self.rows.isEmpty || self.invalidCount > 0 { result.append(.delete(nil)) }
        } else {
            result.append(.inspect)
        }
        return result
    }

    private func titleAndIcon(_ op: LunelleAccountOperation) -> (String, String) {
        switch op {
        case .save, .saveForMigration: return (tr("Сохранить в Связке ключей", "Back up to Keychain"), "key.fill")
        case .inspect:
            return self.unlocked
                ? (tr("Обновить список", "Refresh list"), "arrow.clockwise")
                : (tr("Открыть резервные копии", "View backups"), "lock.open")
        case let .restore(id):
            return (id == nil ? tr("Восстановить аккаунты", "Restore accounts") : tr("Восстановить", "Restore"), "arrow.triangle.2.circlepath")
        case let .delete(id):
            return (id == nil ? tr("Удалить все копии", "Delete all backups") : tr("Удалить копию", "Delete backup"), "trash")
        }
    }

    override func numberOfSections(in tableView: UITableView) -> Int { self.unlocked ? 2 : 1 }
    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        section == 0 ? self.actions.count : self.rows.count
    }

    override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        section == 0 ? "Lunelle Codex" : tr("На этом iPhone", "On this iPhone")
    }

    override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        if section == 1 {
            if self.invalidCount > 0 {
                return tr("Повреждённые копии пропущены. «Удалить все копии» удалит и их.", "Damaged backups were skipped. Delete all backups also removes them.")
            }
            if self.rows.isEmpty { return tr("Копий пока нет.", "No backups yet.") }
            return tr("Нажмите на копию, чтобы восстановить её или удалить. Статус показывает вход в этот клиент.", "Tap a backup to restore or delete it. Status refers to this client.")
        }
        let info = tr("Для доступа нужны та же подпись и код iPhone. После переустановки копия может быть недоступна. Если Telegram завершил сеанс, войдите по номеру телефона.",
                      "Requires the same signing identity and a device passcode. Removing the app may remove access. Sign in by phone if Telegram ended the session.")
        return self.message.map { $0 + "\n\n" + info } ?? info
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let key = indexPath.section == 0 ? "command" : "backup"
        let cell = tableView.dequeueReusableCell(withIdentifier: key) ?? UITableViewCell(style: .subtitle, reuseIdentifier: key)
        var config = cell.defaultContentConfiguration()
        config.textProperties.numberOfLines = 0
        config.secondaryTextProperties.numberOfLines = 0
        if indexPath.section == 0 {
            let action = self.actions[indexPath.row]
            let (title, icon) = titleAndIcon(action)
            let color: UIColor = action == .delete(nil) ? .systemRed : self.view.tintColor
            config.image = UIImage(systemName: icon)
            config.imageProperties.tintColor = color
            config.text = title
            config.textProperties.color = color
            cell.accessibilityIdentifier = "lunelle.accounts." + icon
        } else {
            let item = self.rows[indexPath.row]
            config.text = item.title.isEmpty ? "ID \(item.userId)" : item.title
            let date = DateFormatter()
            date.locale = Locale(identifier: self.russian ? "ru_RU" : "en_US")
            date.dateStyle = .medium
            date.timeStyle = .short
            let status = item.active ? tr("Выполнен вход", "Signed in") : tr("Нет в приложении", "Not in this app")
            let scope = item.migratable ? tr("С переносом", "Migration allowed") : tr("Только здесь", "This iPhone only")
            config.secondaryText = (item.title.isEmpty ? "" : "ID \(item.userId) · ") + status + "\n" + date.string(from: item.savedAt) + " · " + scope
            config.image = UIImage(systemName: item.active ? "checkmark.circle.fill" : "person.crop.circle")
            config.imageProperties.tintColor = item.active ? .systemGreen : .secondaryLabel
            cell.accessoryType = .disclosureIndicator
        }
        cell.contentConfiguration = config
        cell.accessibilityTraits.insert(.button)
        return cell
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        self.tableView.deselectRow(at: indexPath, animated: true)
        guard !self.busy else { return }
        if indexPath.section == 0 {
            guard self.actions.indices.contains(indexPath.row) else { return }
            self.confirm(self.actions[indexPath.row])
        } else {
            guard self.rows.indices.contains(indexPath.row) else { return }
            let row = self.rows[indexPath.row]
            let prompt = UIAlertController(title: row.title.isEmpty ? "ID \(row.userId)" : row.title, message: nil, preferredStyle: .actionSheet)
            var choices: [LunelleAccountOperation] = [.delete(row.key)]
            if !row.active { choices.insert(.restore(row.key), at: 0) }
            for action in choices {
                prompt.addAction(UIAlertAction(title: self.titleAndIcon(action).0, style: action == .delete(row.key) ? .destructive : .default) { [weak self] _ in
                    self?.confirm(action)
                })
            }
            prompt.addAction(UIAlertAction(title: tr("Отмена", "Cancel"), style: .cancel))
            prompt.popoverPresentationController?.sourceView = tableView.cellForRow(at: indexPath)
            self.present(prompt, animated: true)
        }
    }

    private func confirm(_ operation: LunelleAccountOperation) {
        let detail: String
        let destructive: Bool
        switch operation {
        case .inspect:
            self.start(operation)
            return
        case .delete:
            detail = tr("Будут удалены только выбранные копии в Связке ключей. Входы останутся активны.", "This deletes the selected Keychain backups and leaves active sign-ins intact.")
            destructive = true
        case .save:
            let title = tr("Резервная копия аккаунтов", "Back up accounts")
            let message = tr("Сохранить активные сеансы в Связке ключей? Копии этих аккаунтов будут обновлены. Вариант с переносом разрешает iOS переносить их вместе с зашифрованной резервной копией устройства. Синхронизация через iCloud выключена.",
                             "Save active sessions in Keychain? This replaces their earlier backups. Allow migration lets iOS move them in an encrypted device backup. iCloud Keychain sync is off.")
            let prompt = UIAlertController(title: title, message: message, preferredStyle: .alert)
            prompt.addAction(UIAlertAction(title: tr("Только этот iPhone", "This iPhone only"), style: .default) { [weak self] _ in self?.start(.save) })
            prompt.addAction(UIAlertAction(title: tr("Разрешить перенос", "Allow migration"), style: .default) { [weak self] _ in self?.start(.saveForMigration) })
            prompt.addAction(UIAlertAction(title: tr("Отмена", "Cancel"), style: .cancel))
            self.present(prompt, animated: true)
            return
        case .saveForMigration:
            return
        case .restore:
            detail = tr("Добавить отсутствующие аккаунты из Связки ключей? Telegram проверит, действуют ли сеансы.", "Add missing accounts from Keychain? Telegram will check whether the sessions are still active.")
            destructive = false
        }
        let title = self.titleAndIcon(operation).0
        let prompt = UIAlertController(title: title, message: detail, preferredStyle: .alert)
        prompt.addAction(UIAlertAction(title: tr("Отмена", "Cancel"), style: .cancel))
        prompt.addAction(UIAlertAction(title: tr("Продолжить", "Continue"), style: destructive ? .destructive : .default) { [weak self] _ in
            self?.start(operation)
        })
        self.present(prompt, animated: true)
    }

    private func start(_ operation: LunelleAccountOperation) {
        guard !self.busy, let perform = self.perform else { return }
        self.busy = true
        self.navigationController?.isModalInPresentation = true
        self.navigationItem.rightBarButtonItem?.isEnabled = false
        self.navigationItem.leftBarButtonItem = UIBarButtonItem(customView: self.spinner)
        self.spinner.startAnimating()
        self.tableView.isUserInteractionEnabled = false
        perform(operation)
    }
}
