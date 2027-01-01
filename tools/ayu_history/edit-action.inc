                            let editsLabel = strings.Group_Info_AdminLog + " · " + strings.Channel_AdminLogFilter_EventsEditedMessages
                            items.append(.action(ContextMenuActionItem(text: editsLabel, icon: { theme in
                                return generateTintedImage(image: UIImage(bundleImageName: "Chat/Context Menu/Edit"), color: theme.contextMenu.primaryColor)
                            }, action: { [weak self] _, finish in
                                finish(.dismissWithoutContent)
                                guard let self, case let .peer(currentId) = self.chatLocation, currentId == peer.id,
                                      let current = self.presentationInterfaceState.renderedPeer?.chatMainPeer, current.id == currentId,
                                      let controller = ChatRecentActionsController.lunelleModerationEdits(context: self.context, peer: EnginePeer(current)) else {
                                    return
                                }
                                self.view.endEditing(true)
                                self.push(controller)
                            })))
