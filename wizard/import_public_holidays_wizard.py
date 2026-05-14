# -*- coding: utf-8 -*-
import json
import logging
import urllib.request
import urllib.parse
import urllib.error
from datetime import date, datetime, time
import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

CALENDARIFIC_SUPPORTED_COUNTRY_CODES = {
    'AD', 'AE', 'AF', 'AG', 'AI', 'AL', 'AM', 'AO', 'AR', 'AT', 'AU', 'AW',
    'AZ', 'BA', 'BB', 'BD', 'BE', 'BF', 'BG', 'BH', 'BI', 'BJ', 'BL', 'BM',
    'BN', 'BO', 'BQ', 'BR', 'BS', 'BT', 'BW', 'BY', 'BZ', 'CA', 'CD', 'CF',
    'CG', 'CH', 'CI', 'CK', 'CL', 'CM', 'CN', 'CO', 'CR', 'CU', 'CV', 'CW',
    'CY', 'CZ', 'DE', 'DJ', 'DK', 'DM', 'DO', 'DZ', 'EC', 'EE', 'EG', 'ER',
    'ES', 'ET', 'FI', 'FJ', 'FK', 'FM', 'FO', 'FR', 'GA', 'GB', 'GD', 'GE',
    'GF', 'GG', 'GH', 'GI', 'GL', 'GM', 'GN', 'GP', 'GQ', 'GR', 'GT', 'GU',
    'GW', 'GY', 'HK', 'HN', 'HR', 'HT', 'HU', 'ID', 'IE', 'IL', 'IM', 'IN',
    'IQ', 'IR', 'IS', 'IT', 'JE', 'JM', 'JO', 'JP', 'KE', 'KG', 'KH', 'KI',
    'KM', 'KN', 'KP', 'KR', 'KW', 'KY', 'KZ', 'LA', 'LB', 'LC', 'LI', 'LK',
    'LR', 'LS', 'LT', 'LU', 'LV', 'LY', 'MA', 'MC', 'MD', 'ME', 'MF', 'MG',
    'MH', 'MK', 'ML', 'MM', 'MN', 'MO', 'MP', 'MQ', 'MR', 'MS', 'MT', 'MU',
    'MV', 'MW', 'MX', 'MY', 'MZ', 'NA', 'NC', 'NE', 'NF', 'NG', 'NI', 'NL',
    'NO', 'NP', 'NR', 'NU', 'NZ', 'OM', 'PA', 'PE', 'PF', 'PG', 'PH', 'PK',
    'PL', 'PM', 'PR', 'PS', 'PT', 'PW', 'PY', 'QA', 'RE', 'RO', 'RS', 'RU',
    'RW', 'SA', 'SB', 'SC', 'SD', 'SE', 'SG', 'SH', 'SI', 'SJ', 'SK', 'SL',
    'SM', 'SN', 'SO', 'SR', 'SS', 'ST', 'SV', 'SX', 'SY', 'SZ', 'TC', 'TD',
    'TG', 'TH', 'TJ', 'TK', 'TL', 'TM', 'TN', 'TO', 'TR', 'TT', 'TV', 'TW',
    'TZ', 'UA', 'UG', 'US', 'UY', 'UZ', 'VA', 'VC', 'VE', 'VG', 'VI', 'VN',
    'VU', 'WF', 'WS', 'YE', 'YT', 'ZA', 'ZM', 'ZW',
}

CALENDARIFIC_API_URL = 'https://calendarific.com/api/v2/holidays'


class ImportPublicHolidaysWizard(models.TransientModel):
    _name = 'get.public.holidays.wizard'
    _description = 'Import Public Holidays from Calendarific'

    # ------------------------------------------------------------------
    # Fields
    # ------------------------------------------------------------------
    country_id = fields.Many2one(
        comodel_name='res.country',
        string='Country',
        required=True,
        domain="[('code', 'in', supported_country_codes)]",
        help='Only countries supported by the Calendarific API are shown.',
    )
    supported_country_codes = fields.Json(
        compute='_compute_supported_country_codes',
        default=lambda self: list(CALENDARIFIC_SUPPORTED_COUNTRY_CODES),
    )
    year = fields.Integer(
        string='Year',
        required=True,
        default=lambda self: date.today().year,
    )

    existing_count = fields.Integer(
        string='Existing Holidays',
        compute='_compute_existing_count',
    )
    show_replace_warning = fields.Boolean(
        compute='_compute_existing_count',
    )
    warning_message = fields.Char(
        compute='_compute_existing_count',
    )
    replace_confirmed = fields.Boolean(
        string='Replace Confirmed',
        default=False,
    )

    # ------------------------------------------------------------------
    # Computed helpers
    # ------------------------------------------------------------------
    @api.depends()
    def _compute_supported_country_codes(self):
        for rec in self:
            rec.supported_country_codes = list(CALENDARIFIC_SUPPORTED_COUNTRY_CODES)

    @api.depends('country_id', 'year')
    def _compute_existing_count(self):
        """
        Check if resource.calendar.leaves records already exist for this year
        (resource_id=False means company-wide public holidays).
        """
        for rec in self:
            if not rec.year:
                rec.existing_count = 0
                rec.show_replace_warning = False
                rec.warning_message = ''
                continue

            year_start = datetime.combine(date(rec.year, 1, 1), time.min)
            year_end = datetime.combine(date(rec.year, 12, 31), time.max)

            existing = self.env['resource.calendar.leaves'].search([
                ('resource_id', '=', False),
                ('calendar_id', '=', False),
                ('date_from', '>=', fields.Datetime.to_string(year_start)),
                ('date_from', '<=', fields.Datetime.to_string(year_end)),
            ])

            if not existing:
                rec.existing_count = 0
                rec.show_replace_warning = False
                rec.warning_message = ''
                continue

            rec.existing_count = len(existing)
            rec.show_replace_warning = True
            rec.warning_message = _(
                '%(count)d public holiday(s) already exist for %(year)s. '
                'Importing will delete them and replace with %(new_country)s holidays. '
                'Please confirm below.',
                count=len(existing),
                year=rec.year,
                new_country=rec.country_id.name if rec.country_id else '',
            )

    # ------------------------------------------------------------------
    # Onchange
    # ------------------------------------------------------------------
    @api.onchange('country_id', 'year')
    def _onchange_reset_confirmation(self):
        self.replace_confirmed = False

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    @api.constrains('year')
    def _check_year(self):
        for rec in self:
            if rec.year and (rec.year < 1900 or rec.year > 2100):
                raise ValidationError(_('Please enter a valid year between 1900 and 2100.'))

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------
    def _get_api_key(self):
        api_key = self.env['ir.config_parameter'].sudo().get_param(
            'get_public_holidays.calendarific_api_key'
        )
        if not api_key:
            raise UserError(_(
                'Calendarific API key is not configured.\n\n'
                'Please go to Settings → Technical → Calendarific API Key and enter your key.\n'
                'Sign up for free at https://calendarific.com to get 500 calls/month.'
            ))
        return api_key

    def _fetch_holidays_from_api(self, country_code, year, api_key):
        params = urllib.parse.urlencode({
            'api_key': api_key,
            'country': country_code,
            'year': year,
            'type': 'national,local,religious,observance',
        })
        url = f'{CALENDARIFIC_API_URL}?{params}'

        try:
            req = urllib.request.Request(url, headers={
                'Accept': 'application/json',
                'User-Agent': (
                    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) '
                    'Chrome/124.0.0.0 Safari/537.36'
                ),
            })
            with urllib.request.urlopen(req, timeout=15) as response:
                raw = response.read().decode('utf-8')
        except urllib.error.HTTPError as exc:
            body = exc.read().decode('utf-8', errors='ignore')
            _logger.error('Calendarific API HTTP error %s: %s', exc.code, body)
            if exc.code == 401:
                raise UserError(_(
                    'Invalid Calendarific API key (HTTP 401). '
                    'Please check your key in Settings → Technical → Calendarific API Key.'
                ))
            elif exc.code == 422:
                raise UserError(_(
                    'The country or year combination is not supported by Calendarific (HTTP 422).'
                ))
            else:
                raise UserError(_(
                    'Calendarific API returned an error (HTTP %(code)s). '
                    'Please try again later.\n\nDetails: %(details)s',
                    code=exc.code,
                    details=body[:300],
                ))
        except urllib.error.URLError as exc:
            raise UserError(_(
                'Could not connect to the Calendarific API.\n\n'
                'Please check your internet connection.\n\nError: %(reason)s',
                reason=str(exc.reason),
            ))

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            raise UserError(_('Unexpected response from Calendarific API. Please try again.'))

        meta = payload.get('meta', {})
        if meta.get('code') != 200:
            raise UserError(_(
                'Calendarific API error (code %(code)s): %(detail)s',
                code=meta.get('code'),
                detail=meta.get('error_detail', _('Unknown error')),
            ))

        result = []
        for h in payload.get('response', {}).get('holidays', []):
            try:
                date_str = h['date']['iso'][:10]
                result.append({
                    'name': h.get('name', _('Holiday')),
                    'date': date.fromisoformat(date_str),
                })
            except (KeyError, ValueError) as exc:
                _logger.warning('Skipping malformed holiday: %s — %s', h, exc)
        return result

    def _get_company_calendars(self):
        """Return all resource.calendar records for the current company."""
        company = self.env.company
        calendars = self.env['resource.calendar'].search([
            ('company_id', '=', company.id),
        ])
        if not calendars:
            raise UserError(_(
                'No work schedules found for company %(company)s. '
                'Please configure at least one work schedule.',
                company=company.name,
            ))
        return calendars

    # ------------------------------------------------------------------
    # Main action
    # ------------------------------------------------------------------
    def action_import(self):
        self.ensure_one()

        if self.show_replace_warning and not self.replace_confirmed:
            raise UserError(_(
                'Please confirm that you want to replace the existing %(count)d holiday(s) '
                'for %(year)s by checking the confirmation box, then click Import again.',
                count=self.existing_count,
                year=self.year,
            ))

        api_key = self._get_api_key()
        country_code = self.country_id.code.upper()
        year = self.year

        if country_code not in CALENDARIFIC_SUPPORTED_COUNTRY_CODES:
            raise UserError(_(
                '%(country)s is not supported by the Calendarific API.',
                country=self.country_id.name,
            ))

        # --- Delete existing global public holidays for this year ---
        if self.replace_confirmed:
            year_start = datetime.combine(date(year, 1, 1), time.min)
            year_end = datetime.combine(date(year, 12, 31), time.max)
            to_delete = self.env['resource.calendar.leaves'].search([
                ('resource_id', '=', False),
                ('calendar_id', '=', False),
                ('date_from', '>=', fields.Datetime.to_string(year_start)),
                ('date_from', '<=', fields.Datetime.to_string(year_end)),
            ])
            deleted_count = len(to_delete)
            to_delete.unlink()
            _logger.info('Deleted %d existing public holidays for year %s', deleted_count, year)

        # --- Fetch from Calendarific ---
        holidays = self._fetch_holidays_from_api(country_code, year, api_key)

        if not holidays:
            raise UserError(_(
                'Calendarific returned no holidays for %(country)s in %(year)s.',
                country=self.country_id.name,
                year=year,
            ))

        # --- Build existing dates set for duplicate detection ---
        year_start = datetime.combine(date(year, 1, 1), time.min)
        year_end = datetime.combine(date(year, 12, 31), time.max)
        existing_leaves = self.env['resource.calendar.leaves'].search([
            ('resource_id', '=', False),
            ('calendar_id', '=', False),
            ('date_from', '>=', fields.Datetime.to_string(year_start)),
            ('date_from', '<=', fields.Datetime.to_string(year_end)),
        ])
        existing_dates = set(leave.date_from.date().isoformat() for leave in existing_leaves)

        # --- Create one global record per holiday (no calendar_id = applies to all) ---
        created = 0
        skipped = 0
        vals_list = []

        for h in holidays:
            h_date_str = h['date'].isoformat()
            if h_date_str in existing_dates:
                skipped += 1
                continue
            # Convert local midnight→UTC so the holiday stays within one calendar day
            tz = pytz.timezone(self.env.company.resource_calendar_id.tz or 'UTC')
            local_start = tz.localize(datetime.combine(h['date'], time.min))
            local_end = tz.localize(datetime.combine(h['date'], time(23, 59, 59)))
            utc_start = local_start.astimezone(pytz.UTC).replace(tzinfo=None)
            utc_end = local_end.astimezone(pytz.UTC).replace(tzinfo=None)
            vals_list.append({
                'name': h['name'],
                'calendar_id': False,   # no calendar = global, shows on all schedules
                'resource_id': False,   # no resource = company-wide
                'date_from': fields.Datetime.to_string(utc_start),
                'date_to': fields.Datetime.to_string(utc_end),
            })
            existing_dates.add(h_date_str)

        if vals_list:
            self.env['resource.calendar.leaves'].create(vals_list)
            created = len(vals_list)

        # --- Feedback ---
        if created == 0 and skipped > 0:
            message = _(
                'No new holidays were imported — all %(skipped)d holidays for '
                '%(country)s %(year)s already exist.',
                skipped=skipped,
                country=self.country_id.name,
                year=year,
            )
        elif skipped == 0:
            message = _(
                'Successfully imported %(created)d public holidays for %(country)s %(year)s.',
                created=created,
                country=self.country_id.name,
                year=year,
            )
        else:
            message = _(
                'Successfully imported %(created)d public holidays for %(country)s %(year)s. '
                '%(skipped)d duplicate(s) skipped.',
                created=created,
                country=self.country_id.name,
                year=year,
                skipped=skipped,
            )

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Public Holidays Imported'),
                'message': message,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
