# Changelog

Alle nennenswerten Änderungen am Rust-Crate `churchtools-api` und am Python-Paket `churchtools-api-rs`. Die Versionen
folgen [SemVer](https://semver.org/lang/de/): neue Funktionen und inkompatible Änderungen erhöhen die Minor-Version,
reine Fehlerkorrekturen die Patch-Version. Wie Versionen und ChurchTools-Versionen zusammenhängen, steht im README unter
„ChurchTools-Versionen und Kompatibilität“. Die Doku-Seite zeigt diese Datei als „Änderungen je Version“.

Jede Version hat denselben Aufbau, `codegen/changelog.py` prüft ihn:

- Überschrift `## [Version] – JJJJ-MM-TT` (vor der Veröffentlichung `## [Unreleased]`).
- Erste Zeile: `ChurchTools <Version> (Build <Nummer>) · <n> Operationen · <n> Modelle`.
- Ein Satz, was die Version ausmacht.
- Danach nur die Abschnitte, die etwas enthalten, in dieser Reihenfolge: `### Inkompatibel` (jeweils mit dem, was
  beim Umstieg zu ändern ist), `### Neu`, `### Geändert`, `### Korrigiert`.

## [0.6.1] – 2027-01-02

ChurchTools 3.140.2 (Build 32976) · 898 Operationen · 1203 Modelle

Aktualisierte Abhängigkeiten, ohne Änderung an der API des Clients.

### Geändert

- Rust-Abhängigkeiten aktualisiert, darunter reqwest 0.13.6, rustls 0.23.49, serde 1.0.230, serde_json 1.0.158,
  chrono 0.4.46 und thiserror 2.0.31. TLS läuft weiter über rustls mit `ring`; rustls markiert diesen Anbieter seit
  0.23.48 als veraltet, weil er keinen Post-Quanten-Schlüsselaustausch kann, an der Verbindung selbst ändert sich nichts.

## [0.6.0] – 2027-01-01

ChurchTools 3.140.2 (Build 32976) · 898 Operationen · 1203 Modelle

Update auf ChurchTools 3.140.2, das die Mitgliedschafts-Automatisierung in Gruppen umbaut; Varianten tragen jetzt
feste Namen.

### Inkompatibel

- `MembershipAutomationDefinition.when_no_match` ist optional (Rust: `Option<MembershipAutomationStatusPolicy>`) und
  veraltet: Seit 3.140.2 steht die Regel für Personen ohne Treffer in jeder Regel
  (`MembershipAutomationRule.when_no_match`). Ein 3.140.2-Server liefert das Feld nicht mehr und lehnt eine Definition
  im alten Format ab; die Wirkung `keep` heißt dort `pass` (`MembershipAutomationPassEffect`), `create` heißt `add`.
- Beim Anlegen von Automatisierungs-Regeln (`MembershipAutomationRule.when_absent`, `MembershipAutomationStatusPolicy`)
  nehmen die Felder nur noch die Modelle von 3.140.2 an: `MembershipAutomationPassEffect` statt
  `MembershipAutomationKeepEffect`, `MembershipAutomationRuleWhenAbsentAddOrUpdate` statt
  `MembershipAutomationRuleWhenAbsentVariant2`. Antworten älterer Server werden weiter gelesen.

### Neu

- Varianten einer Auswahl (oneOf) heißen nach dem Wert, der sie unterscheidet, statt nach ihrer Position, etwa
  `MembershipAutomationRuleWhenAbsentCreate` statt `MembershipAutomationRuleWhenAbsentVariant2` oder
  `PermissionPersonWithOriginsOriginsItemPerson` statt `PermissionPersonWithOriginsOriginsItemVariant4`. So behält ein
  Name seine Bedeutung, wenn ChurchTools Varianten umsortiert oder ergänzt. Die bisherigen Namen bleiben als veraltete
  Aliase erhalten.
- ChurchTools 3.140.2: `MembershipAutomationRule.when_no_match`, `MembershipAutomation.configuration_warnings`,
  `MembershipAutomationRunSummary.rules`, `MembershipAutomationRunSample.rule_outcomes` und
  `MembershipAutomationRunSample.contributing_rule_ids` (statt `rule_id`, das veraltet ist).

## [0.5.0] – 2027-01-01

ChurchTools 3.140.1 (Build 32974) · 898 Operationen · 1196 Modelle

Der Client berücksichtigt ältere ChurchTools-Versionen (ab 3.138.1) und kommt mit Ergänzungen neuerer zurecht.

### Inkompatibel

- Antwortfelder, die ChurchTools nach 3.138.1 eingeführt hat, sind nicht mehr Pflicht, weil ältere Server sie nicht
  senden. In Python sind sie `Optional`, in Rust `Option<T>`; vor dem Verwenden auf `None` prüfen. Betroffen sind
  `is_available_in_duplicate_merge` bei Datenbankfeldern (`DbField`, `GroupMemberFieldPersonDbField`,
  `RegistrationConfigFieldsItemField`), `BookingConflict.quantity`, `BulkInfos.status`, `BulkInfos.missing_input`,
  `DonationReceipt.email_approved`, `Donator.donation_receipt_email_approved`, `HtmlTemplate.content_version`,
  `Image.ai_generated`, `PostImageMeta.ai_generated`, `PermissionDefinition.is_publicly_assignable`,
  `PermissionModification.created_date`, `PermissionModification.created_person`,
  `PermissionModification.modified_date`, `PermissionModification.modified_person`,
  `PersonMergeInfo.sync_conflict_source_ids`, `Routine.trigger_key` und `preview_person_ids` in
  `permissions.assignment_targets.person_summary.query()`. Dasselbe gilt für
  `GetSecuritylevelsIdResponse.sort_key` und `GetSecuritylevelsIdResponse.data`, weil `security_levels.create()` und
  `security_levels.patch()` bis 3.138.3 ohne sie antworten.
- Rust: Die Query-Structs haben das zusätzliche Feld `extra`. Wer ein Query-Struct ohne `..Default::default()`
  anlegt, ergänzt das.

### Neu

- `client.server_version()` nennt Version und Build des Servers (`GET /info`, einmal abgefragt).
- `NotSupported` (ein `NotFound`; Rust: `Error::NotSupported`, `Error::is_not_supported()`): Ein Endpunkt, den es
  erst seit einer neueren ChurchTools-Version gibt, antwortet auf einem älteren Server mit `404` (bei einer neuen
  Methode auf einem bekannten Pfad mit `405`); der Fehler nennt die nötige und die vorhandene Version.
- ChurchTools 3.140.1: `Donator.has_expense_donation` (ob eine Spende einen Verzicht auf Aufwendungsersatz
  enthält) und `ProbeMembershipTraversalExpressionData.group_ids` (Mitgliedschaft in einer von mehreren Gruppen).
- `extra_query` bei allen Methoden (Rust: Feld `extra` der Query-Structs) übergibt Query-Parameter, die der Client
  nicht kennt, etwa aus einer neueren ChurchTools-Version.
- Argumente mit fester Werteliste nehmen in Python neben den bekannten Werten jeden `str` oder `int` an, wie es
  Antworten schon tun.
- Operationen, Argumente und Felder, die neuer als ChurchTools 3.138.1 sind, tragen in der Beschreibung
  „Since ChurchTools …“.
- Was ChurchTools 3.139.0 und 3.140.0 gestrichen haben, ist wieder da und als veraltet markiert, damit Code für
  ältere Server weiter funktioniert: die Modelle `BulkFollowUpActionCreate`, `BulkFollowUpActionCreateDuration`,
  `BulkMemberEmailActionCreate`, `ClientUpdate`, `ProbeTraversalExpression`, `ProbeTraversalExpressionData`,
  `PostSecuritylevelsIdResponse` und `PatchSecuritylevelsIdResponse` sowie in `Config` und `GetConfigResponse` die
  Felder `feature_eubp`, `feature_finance_donators_datatable`, `feature_old_group_module` und
  `feature_person_probe_filter`.

## [0.4.0] – 2026-12-15

ChurchTools 3.140.0 (Build 32971) · 898 Operationen · 1188 Modelle

Update auf ChurchTools 3.140.0 mit 23 neuen Endpunkten, unter anderem für Mitgliedschafts-Automatisierungen in Gruppen
und den Versand von Zuwendungsbestätigungen.

### Inkompatibel

- Die Bulk-Jobs `create-follow-up` und `send-member-email` entfallen (`bulk_jobs.enqueue()`, `bulk_jobs.infos()`),
  ebenso ihre Modelle `BulkFollowUpActionCreate` und `BulkMemberEmailActionCreate`.
- Die Probes `probe-person-avatar` und `probe-person-email` entfallen (`Probe.key`, `ProbeInvocation.probe`).
- `Config.feature_eubp`, `Config.feature_finance_donators_datatable` und `Config.feature_person_probe_filter`
  entfallen (ebenso in `GetConfigResponse`).
- Rust: `finance.clients.update()` nimmt `ClientCreate` statt `ClientUpdate`; die Spec nutzt für Anlegen und Ändern
  dasselbe Schema, `ClientUpdate` entfällt. Typangabe umbenennen; in Python ändert sich nichts.
- Neue Pflichtfelder in Antworten: `is_available_in_duplicate_merge` bei Datenbankfeldern (`DbField`,
  `GroupMemberFieldPersonDbField`, `RegistrationConfigFieldsItemField`), `HtmlTemplate.content_version`,
  `DonationReceipt.email_approved`, `Donator.donation_receipt_email_approved`, `BookingConflict.quantity`,
  `BulkInfos.status`, `BulkInfos.missing_input` und `preview_person_ids` in
  `permissions.assignment_targets.person_summary.query()`. Wer diese Modelle selbst anlegt, muss die Felder setzen.
- `Profile.profile_type` ist ein beliebiger Text statt `campus`/`church` (neu ist `network`).
- `RegistrationConfig.minimum_age` und `RegistrationConfigAdmin.minimum_age` sind veraltet und nicht mehr Pflicht
  (Rust `Option<i64>` statt `i64`); das Mindestalter steht jetzt in `Config.privacy_policy_minimum_age`.
- Rust: `BulkTagCreate.tag_id` und `BulkTagCreate.tag_name` sind `null`-fähig und damit `Option<Option<T>>`.

### Neu

- 23 Endpunkte: Mitgliedschafts-Automatisierung in Gruppen (`groups.members.automation.get()`,
  `groups.members.automation.create()`, `groups.members.automation.patch()`,
  `groups.members.automation.get_migration_preview()`, `groups.members.automation.controls.list()`,
  `groups.members.automation.controls.update()`, `groups.members.automation.runs.list()`,
  `groups.members.automation.runs.get()`, `groups.members.automation.runs.create()`), Zuwendungsbestätigungen
  (`finance.donators.receipts.send()`, `finance.donators.receipts.delivery()`,
  `finance.donators.receipts.get_delivery_preview()`, `finance.donators.receipts.get_email_preview()`,
  `finance.clients.confirm_tax_office()`, `finance.clients.revoke_tax_office()`, `donation_receipt_access.get()`,
  `donation_receipt_access.authorize()`, `donation_receipt_access.get_pdf()`), E-Rechnungen
  (`finance.bills.get_electronic_invoice()`, `finance.bills.electronic_invoice.inspect()`), `calendars.ics_import()`,
  `logs.list_domain_types()` und `tags.replace_for_object()`.
- Optionale Argumente und Felder, z. B. `receipt_filter` bei `finance.donators.list()`, `domain_type` und
  `order_by` bei `logs.list()`, `group_id` bei `permissions.get_locked()`, `cleanup` bei
  `permissions.list_assignment_targets()`, `content_version` bei `html_templates.patch()`.
- `DbFieldOption.is_deletable` und `DbFieldOption.is_name_editable` (seit ChurchTools 3.139.1).
- Uploads mit genau einer Datei (`calendars.ics_import()`) nehmen ein `Upload` statt einer Liste.

### Geändert

- `finance.eubp.submissions.send()` gibt die `EubpSubmission` zurück statt nichts.
- `API_VERSION`/`API_BUILD` sind `3.140.0`/`32971`.

## [0.3.0] – 2026-11-23

ChurchTools 3.139.0 (Build 32955) · 875 Operationen · 1143 Modelle

Update auf ChurchTools 3.139.0 mit 25 neuen Endpunkten und einigen inkompatiblen Typänderungen.

### Inkompatibel

- Koordinaten in Adressen (`latitude`, `longitude`, `latitudeLoose`, `longitudeLoose`, `geoLat`, `geoLng`) können
  Zahl oder Text sein: Python `float | str | None` statt `str | None`, Rust `serde_json::Value` statt
  `Option<String>`. Wer mit dem Wert rechnet, wandelt ihn selbst um (`float(address.latitude)`). Bei `CheckinPerson`
  sind `latitude`/`longitude` nicht mehr Pflicht.
- `security_levels.create()` und `security_levels.patch()` geben `GetSecuritylevelsIdResponse` zurück (die Stufe
  direkt und zusätzlich unter `data`); `PostSecuritylevelsIdResponse` und `PatchSecuritylevelsIdResponse` entfallen.
  Typangaben im eigenen Code entsprechend umbenennen.
- `ProbeTraversalExpression` (Body von `persons.filter()`) ist aufgeteilt in `ProbeMembershipTraversalExpression`
  und `ProbeRelationshipTraversalExpression`; den passenden Typ wählen.
- Rust: Viele Felder in Bodies zum Ändern sind `null`-fähig und damit `Option<Option<T>>`, z. B. in
  `PatchPersonsIdBody`, `PostPersonsBody` und `PatchGroupsIdBody`: `city: Some(Some("Esslingen".into()))` setzt den
  Wert, `Some(None)` sendet `null`. In Python sind die Argumente nur zusätzlich `None`-fähig.
- `Config.feature_old_group_module` entfällt; `PermissionModification.modified_date` ist Pflicht.

### Neu

- 25 Endpunkte: CCLI (`ccli.authorization()`, `ccli.delete_connection()`, `ccli.songs.list()`, `ccli.songs.get()`,
  `songs.arrangements.files.ccli()`), `events.patch()`, `events.cancel()`, `events.agenda.print()`,
  `events.agenda.items.patch()`, `agenda_templates.items.patch()`, Dienst-Kandidaten (`events.list_candidates()`,
  `events.services.list_candidates()`), Berechtigungen (`permissions.get_overview()`, `permissions.promote()`,
  `permissions.assignment_targets.higher_levels.query()`, `permissions.assignment_targets.person_summary.query()`,
  `permissions.origins.global_.get()`, `permissions.origins.global_.group_roles.get()`), Personen
  (`persons.activate()`, `persons.deactivate()`, `persons.unarchive()`, `persons.get_consentstatus()`),
  `posts.update_seen()`, `reset_password.session()` und `triggers.create()`.
- Optionale Argumente und Felder, z. B. `include=["statistics"]` bei `permissions.list_assignment_targets()`,
  `include=["hasSeen"]` bei `posts.get()`, `include=["usage"]` bei `songs.get()`, `hasSeen`/`imagesMeta` bei
  Beiträgen, `triggerKey` bei Routinen, `statistics` bei `PermissionAssignmentTarget`.
- Doku-Seite „Änderungen je Version“ aus diesem Changelog.

### Geändert

- `PersonPasswordUpdate.old_password` (Argument von `persons.update_password()`) ist optional.
- `permissions.list_assignment_targets()` behält seinen Namen, obwohl es unter `/permissions/assignment-targets` jetzt
  Unterpfade gibt, und `PermissionAssignmentTarget` behält `domain_type` (die Spec führt es nur noch in den Varianten).
- `API_VERSION`/`API_BUILD` sind `3.139.0`/`32955`.

### Korrigiert

- `GroupInformation.note` darf `null` sein: Seit 3.139.0 sendet der Server bei Gruppen ohne Notiz `null` statt `""`.

## [0.2.0] – 2026-11-22

ChurchTools 3.138.3 (Build 32945) · 850 Operationen · 1110 Modelle

Update auf ChurchTools 3.138.3: Sicherheitsstufen neu nummerieren und gegen gleichzeitige Änderungen schützen.

### Neu

- `security_levels.renumber()` (`POST /securitylevels/renumber`) nummeriert die Sicherheitsstufen neu, ohne ihre
  Reihenfolge zu ändern. Danach haben die Stufen andere IDs; gespeicherte IDs müssen neu gelesen werden.
- Optionales Argument `expected_name` bei `security_levels.patch` und `security_levels.delete` (Rust:
  `PatchSecuritylevelsIdBody::expected_name`, `DeleteSecuritylevelsIdQuery::expected_name`). Weicht der Name ab,
  lehnt der Server mit 409 ab (`Conflict`).

### Geändert

- `forcereorder` bei `security_levels.patch` ist veraltet (der Server ignoriert es) und erzeugt eine Warnung.
- `API_VERSION`/`API_BUILD` sind `3.138.3`/`32945`.

## [0.1.0] – 2026-10-30

ChurchTools 3.138.1 (Build 32938) · 849 Operationen · 1110 Modelle

Erste Veröffentlichung.

### Neu

- Rust-Crate `churchtools-api`: `Client`/`ClientBuilder` (`timeout`, `connect_timeout`, `max_response_size`,
  `allow_insecure_http`, `from_env`), generierte Ressourcen (`client.events().list_with(&query)`), Modelle mit
  `Default` und `extra`, lazy Iteratoren `…_iter` und `Client::items`, `Error` mit `is_not_found()`, `status()`,
  `api()`; die HTTP-Bibliothek ist nicht Teil der öffentlichen API (`Method`, `TransportError`).
- Python-Paket `churchtools-api-rs` (Import `churchtools_api`): `Client` mit denselben Optionen, generierte Ressourcen
  (`client.events.list(...)`), Pydantic-Modelle mit `model_extra`, `Paginator`, Ausnahmen `NotFound`,
  `Unauthorized`, `Forbidden`, `UnprocessableEntity`, `ConnectError`, `Timeout`, `ResponseTooLarge`,
  `RedirectError`, `DecodeError`, `InvalidArgument`; Argumente mit fester Werteliste als `Literal[...]`.
- Sicherheit: nur `https://` (Ausnahme `localhost`, sonst `allow_insecure_http`); Token nicht in Debug-Ausgaben
  und Fehlermeldungen; Weiterleitungen 301/302/303 werden nicht verfolgt; leere, `.`- und `..`-Pfadsegmente werden
  abgelehnt; Antwortgröße begrenzt (256 MiB).
- Rate-Limit (`min_interval`) und Wiederholungen: `429` nach `Retry-After` (Sekunden oder Datum), `502`/`503`/`504`
  für idempotente Methoden, Verbindungsfehler einmal.
- Paginierung: ab der zweiten Seite wird die nächste Seite in einem Hintergrund-Thread angefordert, während die
  aktuelle dekodiert und verarbeitet wird; `prefetch(false)` auf `Pages`/`Items` (Rust) und `prefetch(False)` auf
  `Paginator` (Python) schalten das ab.
- Toleranzregeln für Abweichungen der API von der Spec (Zahlen als String, PHP-Nulldatum, `[]` als leeres Objekt,
  Array-Parameter mit `[]`, leere 204-Antworten) und Einzelkorrekturen aus den Live-Tests.
- Datei-Uploads (`Upload`), `login_with_password`, veraltete Endpunkte und Argumente markiert
  (`@deprecated`, `#[deprecated]`), `API_VERSION`/`API_BUILD`, `churchtools_api.__version__`.
- TLS über rustls mit `ring` und dem Trust-Store des Betriebssystems.
- Pakete auf PyPI (Wheels für Linux, macOS und Windows, abi3 ab Python 3.10, dazu ein sdist) und crates.io;
  Mindestversion Rust 1.88.
- Doku-Seite mit Einstieg, Grundlagen, Beispielprojekten und Referenz; alle Beispiele laufen als Tests.
- Lizenz MIT; generierte Dateien zusätzlich CC BY 4.0 (API-Beschreibung von ChurchTools), siehe `NOTICE`.
