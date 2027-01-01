// SPDX-License-Identifier: GPL-2.0-or-later
import UIKit
import TelegramCore
import AccountContext
import TelegramPresentationData

public func lunellePresentHistory(context: AccountContext, peer: Int64? = nil, focus: UUID? = nil) {
    let pd = context.sharedContext.currentPresentationData.with { $0 }
    let ru = pd.strings.baseLanguageCode.lowercased().hasPrefix("ru")
    let controller = LunelleHistoryViewController(store: LunelleHistoryStore(accountPath: context.account.basePath),
                                                  peer: peer, russian: ru, voice: { url in
        return LunelleHistoryVoiceController(url: url, russian: ru)
    })
    controller.focus = focus
    let navigation = UINavigationController(rootViewController: controller)
    navigation.overrideUserInterfaceStyle = pd.theme.overallDarkAppearance ? .dark : .light
    navigation.view.tintColor = pd.theme.rootController.navigationBar.accentTextColor
    context.sharedContext.applicationBindings.presentNativeController(navigation)
}
