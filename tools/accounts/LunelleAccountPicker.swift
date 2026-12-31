import Foundation
import Display
import SwiftSignalKit
import TelegramCore
import AccountContext
import TelegramPresentationData
import AlertComponent

// Opened only from signed-in settings. No auth creation, cleanup, persistence or export.
func lunelleShowAccountPicker(context: AccountContext, present: @escaping (ViewController) -> Void) {
    let pd = context.sharedContext.currentPresentationData.with { $0 }
    let russian = pd.strings.baseLanguageCode.lowercased().hasPrefix("ru")
    func tr(_ r: String, _ e: String) -> String { russian ? r : e }
    let title = tr("Аккаунты на этом устройстве", "Accounts on this device")
    let unavailable = tr("Список аккаунтов изменился. Откройте его ещё раз.", "The account list changed. Please reopen it.")
    let owner = context.account.id.int64
    let isTest = context.account.testingEnvironment

    func alert(_ message: String, _ actions: [AlertScreen.Action]) {
        present(AlertScreen(context: context, configuration: .init(actionAlignment: .vertical), title: title, text: message, actions: actions))
    }
    func changed() { alert(unavailable, [.init(title: pd.strings.Common_OK)]) }
    func rows(_ accounts: [AccountWithInfo]) -> [LunelleAccountChoice] {
        accounts.map { info in
            let name: String
            if case let .user(user) = info.peer {
                name = [user.firstName, user.lastName].compactMap { $0 }.joined(separator: " ")
            } else {
                name = ""
            }
            return LunelleAccountChoice(id: info.account.id.int64, isTest: info.account.testingEnvironment, name: name)
        }
    }

    let _ = (context.sharedContext.activeAccountsWithInfo |> take(1) |> deliverOnMainQueue).startStandalone(next: { snapshot in
        let list = LunelleAccountChoices.visible(rows(snapshot.accounts), owner: owner, primary: snapshot.primary?.int64, isTest: isTest)
        guard let currentIndex = list.firstIndex(where: { $0.id == owner }) else { changed(); return }
        let names = LunelleAccountChoices.titles(list, fallback: tr("Аккаунт", "Account"))
        // AlertScreen parses its body as Markdown. Keep every profile name in
        // literal action labels, never in its formatted body.
        let hasOthers = list.count > 1
        var actions: [AlertScreen.Action] = [
            .init(id: owner, title: tr("Сейчас: ", "Current: ") + names[currentIndex], isEnabled: .single(false))
        ]
        for (index, record) in list.enumerated() where record.id != owner {
            let target = record.id
            actions.append(.init(id: target, title: names[index], action: {
                // Don't select an account that logged out, a different environment,
                // or a stale row after the user switched elsewhere.
                let _ = (context.sharedContext.activeAccountsWithInfo |> take(1) |> deliverOnMainQueue).startStandalone(next: { fresh in
                    guard LunelleAccountChoices.canSwitch(target, records: rows(fresh.accounts), owner: owner, primary: fresh.primary?.int64, isTest: isTest),
                          let id = fresh.accounts.first(where: { $0.account.id.int64 == target && $0.account.testingEnvironment == isTest })?.account.id else { changed(); return }
                    context.sharedContext.switchToAccount(id: id, fromSettingsController: nil, withChatListController: nil)
                })
            }))
        }
        let instructions = !hasOthers
            ? tr("Чтобы войти в другой аккаунт, откройте «Добавить аккаунт» в основных настройках.", "To sign in to another account, open Add Account in the main Settings.")
            : tr("Выберите аккаунт для переключения.", "Select an account to switch to.")
        actions.append(.init(title: hasOthers ? pd.strings.Common_Cancel : pd.strings.Common_OK))
        alert(instructions, actions)
    })
}
