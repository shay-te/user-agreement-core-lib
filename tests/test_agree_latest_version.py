"""agree / disagree record the answer on the document's latest version: a user who agreed to version 1 and agrees again
after version 2 is seeded gets a new record on version 2 (its version, language and text), and the version 1 record
stays as it was."""
import os
import unittest
from datetime import datetime

from tests.test_data.test_utils import sync_create_core_lib_config
from user_agreement_core_lib.data_layers.data.agreement_db.entities.agreement_document import AgreementDocument
from user_agreement_core_lib.data_layers.data.agreement_db.entities.user_agreement_document import UserAgreementDocument
from user_agreement_core_lib.user_agreement_core_lib import UserAgreementCoreLib

TEST_DOC_PATH = os.path.join(os.path.dirname(__file__), 'test_data/test_doc.txt')
LANGUAGE = 'he'
VERSION_1 = 1
VERSION_2 = 2
TEXT_1 = 'version 1 text'
TEXT_2 = 'version 2 text'


class TestAgreeLatestVersion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = sync_create_core_lib_config('./config')
        cls.ua_core_lib = UserAgreementCoreLib(config)
        cls.user_id = 9101
        cls.declining_user_id = 9102

    def _seed(self, doc_name: str, version: int, text: str) -> dict:
        return self.ua_core_lib.seed.seed_document(doc_name, version, LANGUAGE, TEST_DOC_PATH, text)

    def _active_answers(self, user_id: int) -> list:
        with self.ua_core_lib.agreement_document._user_agreement_document_da.db_session.get() as session:
            return (
                session.query(UserAgreementDocument.agreement_document_id, UserAgreementDocument.is_agreed)
                .filter(UserAgreementDocument.user_id == user_id, UserAgreementDocument.deleted_at == None)
                .all()
            )

    def test_agree_after_a_new_version_records_the_new_version(self):
        doc_name = f'latest_doc_{datetime.utcnow().timestamp()}'
        document_1 = self._seed(doc_name, VERSION_1, TEXT_1)
        agreed_1 = self.ua_core_lib.agreement_document.agree(self.user_id, doc_name, LANGUAGE)
        self.assertEqual(agreed_1['agreement_document_id'], document_1['id'])

        document_2 = self._seed(doc_name, VERSION_2, TEXT_2)
        agreed_2 = self.ua_core_lib.agreement_document.agree(self.user_id, doc_name, LANGUAGE)

        self.assertEqual(agreed_2['agreement_document_id'], document_2['id'])
        self.assertTrue(agreed_2['is_agreed'])
        latest = self.ua_core_lib.agreement_document.get_document_latest_version(doc_name, LANGUAGE)
        self.assertEqual(latest[AgreementDocument.id.key], document_2['id'])
        self.assertEqual(latest[AgreementDocument.version.key], VERSION_2)
        self.assertEqual(latest[AgreementDocument.language.key], LANGUAGE)
        self.assertEqual(latest[AgreementDocument.file_text.key], TEXT_2)
        self.assertCountEqual(self._active_answers(self.user_id), [(document_1['id'], True), (document_2['id'], True)])

        again = self.ua_core_lib.agreement_document.agree(self.user_id, doc_name, LANGUAGE)
        self.assertEqual(again['id'], agreed_2['id'])

    def test_disagree_after_a_new_version_records_the_new_version(self):
        doc_name = f'latest_doc_decline_{datetime.utcnow().timestamp()}'
        document_1 = self._seed(doc_name, VERSION_1, TEXT_1)
        self.ua_core_lib.agreement_document.agree(self.declining_user_id, doc_name, LANGUAGE)

        document_2 = self._seed(doc_name, VERSION_2, TEXT_2)
        declined = self.ua_core_lib.agreement_document.disagree(self.declining_user_id, doc_name, LANGUAGE)

        self.assertEqual(declined['agreement_document_id'], document_2['id'])
        self.assertFalse(declined['is_agreed'])
        self.assertFalse(self.ua_core_lib.agreement_document.is_agreed_by_name(self.declining_user_id, doc_name, LANGUAGE))
        self.assertCountEqual(self._active_answers(self.declining_user_id), [(document_1['id'], True), (document_2['id'], False)])
