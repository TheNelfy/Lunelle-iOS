                // Lunelle: explicit manual translation by cloud message ID. No raw text ever sent by this action.
                if #available(iOS 13.0, *) {
                    let target = LunelleQuickTranslationTarget.current()
                    if target != .off, case .enabled = TranslationConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 }).manual {
                        let isRegularCloudText = messages.count == 1 && message.id.namespace == Namespaces.Message.Cloud
                            && message.id.peerId.namespace != Namespaces.Peer.SecretChat && chatPresentationInterfaceState.chatLocation.peerId == message.id.peerId
                            && message.media.isEmpty && !message.text.isEmpty && richTranslationPage == nil
                        let isProtected = isCopyProtected || data.messageActions.isCopyProtected || isExpired || message.containsSecretMedia || message.attributes.contains(where: {
                            $0 is AutoclearTimeoutMessageAttribute || $0 is AutoremoveTimeoutMessageAttribute || $0 is EphemeralMessageAttribute
                        })
                        if isRegularCloudText, !isProtected {
                            let (offered, sourceLanguage) = canTranslateText(context: context, text: message.text, showTranslate: true, ignoredLanguages: translationSettings.ignoredLanguages)
                            if target.allows(native: true, offered: offered, sourceLanguage: sourceLanguage, isRegularCloudText: isRegularCloudText, protected: isProtected) {
                                let ru = chatPresentationInterfaceState.strings.baseLanguageCode.lowercased().hasPrefix("ru")
                                let id = message.id
                                actions.append(.action(ContextMenuActionItem(text: target.actionTitle(russian: ru), icon: { theme in
                                    generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Translate"), color: theme.actionSheet.primaryTextColor)
                                }, action: { c, f in
                                    let open = {
                                        guard LunelleQuickTranslationTarget.current() == target, let host = interfaceInteraction.chatController() as? ChatControllerImpl, host.viewIfLoaded?.window != nil, host.presentedViewController == nil else { return }
                                        let page = LunelleQuickTranslationScreen(context: context, id: id, target: target, russian: ru)
                                        let navigation = UINavigationController(rootViewController: page)
                                        navigation.modalPresentationStyle = .pageSheet
                                        host.present(navigation, animated: true)
                                    }
                                    if let c { c.dismiss(completion: open) }
                                    else { f(.default); DispatchQueue.main.async(execute: open) }
                                })))
                            }
                        }
                    }
                }
