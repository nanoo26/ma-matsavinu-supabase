"""Installment input and persisted plan contracts, using dummy credentials only."""
import io
from unittest.mock import Mock, patch

from financial_cases import expense
from offline_support import OfflineCase, load_offline_module


class InstallmentLimitCases(OfflineCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.module = load_offline_module('app.py', 'offline_installment_limit')
        cls.module.app.config.update(TESTING=True)

    def form(self, count):
        return {'date': '2026-08-10', 'expense_type': 'installments', 'installments_count': count,
                'amount': '75000', 'category': 'רכב', 'payment_method': 'מקס שלום', 'comment': 'נתון מדומה'}

    def test_add_accepts_50_and_72_and_keeps_total_amount_contract(self):
        for count in ('50', '72'):
            with patch.object(self.module, 'insert_expense', return_value=[{'id': 1}]) as insert, patch.object(self.module, 'upsert_payment_plan') as plan:
                response = self.module.app.test_client().post('/add', data=self.form(count))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(insert.call_args.args[2], '75000')
            self.assertEqual(plan.call_args.kwargs['installments_count'], int(count))
            self.assertEqual(plan.call_args.kwargs['total_amount'], 75000)

    def test_invalid_count_never_reaches_expense_or_plan_write(self):
        with patch.object(self.module, 'insert_expense') as insert, patch.object(self.module, 'update_expense') as update, patch.object(self.module, 'upsert_payment_plan') as plan, patch.object(self.module, 'get_expense_by_id', return_value=expense(1, '2026-08-10', 100)), patch('sys.stdout', io.StringIO()):
            for route in ('/add', '/edit/1'):
                for count in ('', '0', '1', '73', '2.5', '-5'):
                    self.assertEqual(self.module.app.test_client().post(route, data=self.form(count)).status_code, 200)
        insert.assert_not_called()
        update.assert_not_called()
        plan.assert_not_called()

    def test_ordinary_installment_edit_and_forms_allow_72(self):
        row = dict(expense(1, '2026-08-10', 75000, 'installments'), installments_count=50)
        with patch.object(self.module, 'get_expense_by_id', return_value=row), patch.object(self.module, 'update_expense') as update, patch.object(self.module, 'upsert_payment_plan') as plan:
            for route in ('/add', '/edit/1'):
                html = self.module.app.test_client().get(route).get_data(as_text=True)
                self.assertIn('max="72"', html)
                self.assertIn('count > 72', html)
            result = self.module.app.test_client().post('/edit/1', data=self.form('72'))
            self.assertEqual(result.status_code, 302)
            self.assertEqual(update.call_args.args[2], 'רכב')
            self.assertEqual(plan.call_args.kwargs['installments_count'], 72)
