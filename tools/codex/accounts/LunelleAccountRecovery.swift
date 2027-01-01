// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import SwiftSignalKit
import TelegramCore
import TelegramPresentationData
import UIKit

private struct LunelleBackupResult {
    var rows: [LunelleBackupRow] = []
    var restore: [LunelleAccountBackup] = []
    var owner: String
    var saved = 0
    var skipped = 0
    var invalid = 0
}

/// The sign-in screen can restore after a reinstall if the same Keychain items
/// survive. It may only finish the exact unauthorized record that opened it.
public func lunellePresentAccountBackup(shared: SharedAccountContext, login: AccountRecordId? = nil) {
    let pd = shared.currentPresentationData.with { $0 }
    let controller = LunelleAccountsViewController(russian: pd.strings.baseLanguageCode.lowercased().hasPrefix("ru"), atLogin: login != nil)
    let observation = (shared.activeAccountContexts |> deliverOnMainQueue).start(next: { [weak controller] snapshot in
        guard let controller else { return }
        let ids = Set(snapshot.accounts.compactMap { _, account, _ -> Int64? in
            if account.account.testingEnvironment { return nil }
            return account.account.peerId.toInt64()
        })
        controller.activeChanged(ids)
    })
    controller.cancelObservation = { observation.dispose() }
    controller.perform = { [weak controller] operation in
        guard let controller else { return }
        let names: Signal<[AccountRecordId: String], NoError>
        if operation.isSave {
            names = shared.activeAccountsWithInfo |> map { snapshot in
                var values: [AccountRecordId: String] = [:]
                for info in snapshot.accounts {
                    guard case let .user(user) = info.peer, !info.account.testingEnvironment else { continue }
                    let fullName = [user.firstName, user.lastName].compactMap { $0 }.joined(separator: " ")
                    values[info.account.id] = user.username.flatMap { $0.isEmpty ? nil : "@" + $0 } ?? fullName
                }
                return values
            }
        } else {
            names = .single([:])
        }
        let snapshot = combineLatest(shared.activeAccountContexts, shared.accountManager.accountRecords(), names)
        |> take(1) |> deliverOnMainQueue
        let _ = snapshot.startStandalone(next: { [weak controller] accounts, view, titles in
            guard let controller else { return }
            let expired = controller.tr("Список аккаунтов изменился. Откройте экран заново.", "The accounts changed. Reopen this screen.")
            guard accounts.currentAuth?.id == login, login == nil || (accounts.accounts.isEmpty && !operation.isSave) else {
                controller.finish(rows: nil, message: expired)
                return
            }
            var peers: [AccountRecordId: Int64] = [:]
            for (id, context, _) in accounts.accounts where !context.account.testingEnvironment {
                peers[id] = context.account.peerId.toInt64()
            }
            let active = Set(peers.values)
            let reason = controller.tr("Доступ к копиям аккаунтов Lunelle Codex", "Access Lunelle Codex account backups")
            LunelleAccountKeychain.access(reason: reason, perform: { vault -> LunelleBackupResult in
                var result = LunelleBackupResult(owner: vault.owner)
                switch operation {
                case .save, .saveForMigration:
                    for record in view.records {
                        guard let peer = peers[record.id] else { continue }
                        guard let item = LunelleAccountBackup.make(record, peer: peer, title: titles[record.id] ?? "", owner: vault.owner, migration: operation == .saveForMigration) else {
                            result.skipped += 1
                            continue
                        }
                        try vault.save(item)
                        result.saved += 1
                    }
                case let .delete(id):
                    try vault.remove(id: id)
                case .inspect, .restore:
                    break
                }
                let (items, invalid) = try vault.load()
                result.invalid = invalid
                result.rows = items.map { item in
                    LunelleBackupRow(key: item.data.peerId, userId: item.userId, title: item.title,
                                     savedAt: item.savedAt, active: active.contains(item.data.peerId), migratable: item.migratable)
                }
                if case let .restore(id) = operation {
                    result.restore = items.filter { id == nil || $0.data.peerId == id }
                }
                return result
            }, completion: { [weak controller] result in
                guard let controller else { return }
                switch result {
                case let .failure(error):
                    let message: String
                    switch error {
                    case .rejected: message = controller.tr("Подтверждение отменено или недоступно.", "Authentication was cancelled or is unavailable.")
                    case .unavailable: message = controller.tr("Проверьте код устройства и доступ к Связке ключей этой подписи.", "Check the device passcode and this signature’s Keychain access.")
                    case .invalid: message = controller.tr("Копия повреждена или несовместима.", "A backup is damaged or incompatible.")
                    }
                    controller.finish(rows: nil, message: message)
                case let .success(value):
                    controller.invalidCount = value.invalid
                    switch operation {
                    case .inspect:
                        controller.finish(rows: value.rows, message: nil)
                    case .delete:
                        controller.finish(rows: value.rows, message: controller.tr("Копии удалены.", "Backups removed."))
                    case .save, .saveForMigration:
                        let saved = controller.tr("Сохранено", "Saved") + " · \(value.saved)"
                        let skipped = value.skipped == 0 ? "" : controller.tr("\nЕщё не готовы к копированию", "\nNot ready for backup") + " · \(value.skipped)"
                        controller.finish(rows: value.rows, message: saved + skipped)
                    case .restore:
                        guard UIApplication.shared.applicationState != .background else {
                            controller.finish(rows: nil, message: nil)
                            return
                        }
                        let restored = shared.accountManager.transaction { transaction -> Int in
                            guard transaction.getCurrentAuth()?.id == login else { return -1 }
                            let records = transaction.getRecords()
                            if login != nil && records.contains(where: LunelleAccountBackup.production) { return -1 }
                            let pending = LunelleAccountBackup.missing(value.restore, records: records, active: active, owner: value.owner)
                            var first: AccountRecordId?
                            for (item, order) in pending {
                                let id = transaction.createRecord([
                                    .environment(AccountEnvironmentAttribute(environment: .production)),
                                    .sortOrder(AccountSortOrderAttribute(order: order)),
                                    .backupData(AccountBackupDataAttribute(data: item.data))
                                ])
                                if first == nil { first = id }
                            }
                            if let first, login != nil {
                                transaction.setCurrentId(first)
                                transaction.removeAuth()
                            }
                            return pending.count
                        }
                        let _ = (restored |> deliverOnMainQueue).startStandalone(next: { [weak controller] count in
                            guard let controller else { return }
                            if count > 0 && login != nil {
                                controller.dismiss(animated: true)
                                return
                            }
                            let message: String
                            if count < 0 {
                                message = expired
                            } else if count == 0 {
                                message = controller.tr("Нет новых аккаунтов для восстановления.", "No missing accounts to restore.")
                            } else {
                                message = controller.tr("Передано на проверку Telegram", "Pending Telegram validation") + " · \(count)"
                            }
                            controller.finish(rows: value.rows, message: message)
                        })
                    }
                }
            })
        })
    }
    let navigation = UINavigationController(rootViewController: controller)
    navigation.overrideUserInterfaceStyle = pd.theme.overallDarkAppearance ? .dark : .light
    shared.applicationBindings.presentNativeController(navigation)
}
