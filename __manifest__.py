# -*- coding: utf-8 -*-
{
    'name': 'Get Public Holidays',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Time Off',
    'summary': 'Import public holidays by country and year using the Calendarific API',
    'description': """
        This module adds an "Import Public Holidays" wizard to the Time Off → Public Holidays
        list view. Select a country and year, click Import, and all public holidays are fetched
        from the Calendarific API and created as Odoo public holiday records.

        Features:
        - Filter countries to only Calendarific-supported ones
        - Skip duplicate holidays (same date + country)
        - Warn and confirm before replacing holidays when country changes
        - Delete holidays only for the same country + year combination
        - Store the Calendarific API key securely in Odoo Settings
    """,
    'author': 'Yushan Jayaweera',
    'website': '',
    'license': 'LGPL-3',
    'depends': [
        'hr_holidays',
        'base_setup',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/res_config_settings_views.xml',
        'wizard/import_public_holidays_wizard_views.xml',
        'views/public_holiday_list_action.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
