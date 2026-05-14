# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    calendarific_api_key = fields.Char(
        string='Calendarific API Key',
        config_parameter='get_public_holidays.calendarific_api_key',
        help=(
            'Your Calendarific API key. Sign up for free at https://calendarific.com '
            'to get 500 API calls per month at no cost.'
        ),
    )
