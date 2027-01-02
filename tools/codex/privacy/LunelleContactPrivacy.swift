// SPDX-License-Identifier: GPL-2.0-or-later
import Postbox

/// A session backup contains no choice to upload the current device's address book.
/// Only set the preference if restoring into a fresh database.
func lunelleInitializeRestoredContacts(transaction: Transaction) {
    if transaction.getPreferencesEntry(key: PreferencesKeys.contactsSettings) == nil {
        transaction.updatePreferencesEntry(key: PreferencesKeys.contactsSettings, { _ in
            return PreferencesEntry(ContactsSettings(synchronizeContacts: false))
        })
    }
}
