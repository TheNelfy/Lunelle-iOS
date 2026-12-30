import Foundation
import Display
import SwiftSignalKit
import AccountContext
import AlertComponent
import TelegramCore
import TelegramPresentationData
import TelegramUIPreferences

func lunelleAppearanceBackupTitle(_ strings: PresentationStrings) -> String {
    return strings.baseLanguageCode.lowercased().hasPrefix("ru") ? "Копия настроек оформления" : "Appearance settings backup"
}

func lunelleShowAppearanceBackup(context: AccountContext, present: @escaping (ViewController) -> Void) {
    let pd = context.sharedContext.currentPresentationData.with { $0 }
    let title = lunelleAppearanceBackupTitle(pd.strings)
    let ru = pd.strings.baseLanguageCode.lowercased().hasPrefix("ru")
    func local(_ r: String, _ e: String) -> String { ru ? r : e }
    let cancel = AlertScreen.Action(title: pd.strings.Common_Cancel)
    func alert(_ text: String, _ actions: [AlertScreen.Action]) {
        present(AlertScreen(context: context, configuration: .init(actionAlignment: .vertical), title: title, text: text, actions: actions))
    }
    func report(_ text: String) { alert(text, [.init(title: pd.strings.Common_OK)]) }
    func fail(_ failure: LunelleVaultFailure) {
        switch failure {
        case .cancelled: break
        case .missing:
            report(local("На этом устройстве нет копии для этой подписи приложения.", "No backup exists on this device for this signed app."))
        case .invalid:
            report(local("Формат копии неизвестен или повреждён. Настройки не изменены.", "Unknown or damaged backup. No settings changed."))
        case .unavailable:
            report(local("Разблокируйте устройство и проверьте, что включён код-пароль. Копия не изменена.", "Unlock the device and make sure a passcode is set. The backup was not changed."))
        case .wrongGroup:
            report(local("У этой подписи нет доступа к личной Связке ключей Lunelle.", "This signature cannot access Lunelle’s private Keychain group."))
        case let .keychain(code):
            report(local("Связка ключей не выполнила операцию. Код: ", "Keychain could not complete this operation. Code: ") + String(code))
        }
    }
    func run(_ operation: LunelleAppearanceVault.Operation) {
        let reason = local("Подтвердите действие с копией настроек Lunelle.", "Authorize this Lunelle settings backup operation.")
        LunelleAppearanceVault.perform(operation, reason: reason) { result in
            switch result {
            case let .failure(error): fail(error)
            case let .success(value):
                switch operation {
                case .save:
                    report(local("Копия настроек сохранена на этом устройстве.", "Settings were backed up on this device."))
                case .remove:
                    report(local("Копия удалена. Действующие настройки сохранены.", "Backup deleted. Your current settings were not changed."))
                case .restore:
                    guard let saved = value,
                          let chat = PresentationFontSize(rawValue: Int32(saved.chatSize)),
                          let list = PresentationFontSize(rawValue: Int32(saved.listSize)) else {
                        fail(.invalid)
                        return
                    }
                    // Mutate the latest preferences inside the ordinary app-wide
                    // appearance transaction, never replace a full record.
                    let _ = (updatePresentationThemeSettingsInteractively(accountManager: context.sharedContext.accountManager, { current in
                        var updated = current
                        updated.useSystemFont = saved.systemSize
                        updated.fontSize = chat
                        updated.listsFontSize = list
                        updated.chatBubbleSettings.serifMessageFont = saved.serif
                        return updated
                    }) |> deliverOnMainQueue).start(completed: {
                        UserDefaults.standard.set(saved.badge, forKey: LunelleAppearanceVault.badgeKey)
                        NotificationCenter.default.post(name: LunelleAppearanceVault.badgeChanged, object: nil)
                        report(local("Настройки оформления восстановлены.", "Appearance settings restored."))
                    })
                }
            }
        }
    }
    alert(local(
        "На этом iPhone сохраняются только размеры текста в чатах и списках, системный размер, шрифт сообщений и значок в заголовке чата. Сохранение заменяет прежнюю копию; восстановление заменяет только эти общие настройки. Аккаунты, переписка и данные для входа не копируются.",
        "This iPhone stores only chat and list text sizes, the system-size setting, message typeface and chat title badge. Saving replaces the previous backup. Restoring replaces only these app-wide settings. Accounts, messages and sign-in data are not backed up."
    ), [
        .init(title: local("Сохранить настройки", "Save settings"), action: {
            let _ = (context.sharedContext.accountManager.sharedData(keys: Set([ApplicationSpecificSharedDataKeys.presentationThemeSettings]))
            |> take(1) |> deliverOnMainQueue).start(next: { view in
                let current = view.entries[ApplicationSpecificSharedDataKeys.presentationThemeSettings]?.get(PresentationThemeSettings.self) ?? PresentationThemeSettings.defaultSettings
                guard let snapshot = LunelleAppearanceSnapshot(systemSize: current.useSystemFont, chatSize: current.fontSize.rawValue, listSize: current.listsFontSize.rawValue, serif: current.chatBubbleSettings.serifMessageFont, badge: UserDefaults.standard.bool(forKey: LunelleAppearanceVault.badgeKey)) else {
                    fail(.invalid)
                    return
                }
                run(.save(snapshot))
            })
        }),
        .init(title: local("Восстановить настройки", "Restore settings"), action: { run(.restore) }),
        .init(title: local("Удалить только копию", "Delete backup only"), type: .destructive, action: { run(.remove) }),
        cancel
    ])
}
