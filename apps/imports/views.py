from zipfile import BadZipFile

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render
from django.utils.translation import gettext as _
from openpyxl.utils.exceptions import InvalidFileException

from apps.accounts.models import User
from apps.imports.forms import WorkbookImportForm
from apps.imports.parser import MissingWorkbookHeaderError, parse_sheet
from apps.imports.services import import_parsed_sheet


def _can_import(actor) -> bool:
    return actor.is_application_admin or actor.role == User.Role.DIRECTION_MANAGER


@login_required
def workbook_import(request):
    if not _can_import(request.user):
        raise PermissionDenied
    form = WorkbookImportForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        actor=request.user,
    )
    result = None
    if request.method == "POST" and form.is_valid():
        if form.selected_department is None:
            form.add_error(None, _("Your account must be assigned to a department."))
        else:
            dry_run = request.POST.get("action") != "import"
            try:
                parsed_sheet = parse_sheet(
                    form.cleaned_data["workbook"],
                    form.cleaned_data["language"],
                    form.cleaned_data["sheet_name"],
                )
                result = import_parsed_sheet(
                    parsed_sheet=parsed_sheet,
                    plan_year=form.cleaned_data["plan_year"],
                    department=form.selected_department,
                    dry_run=dry_run,
                    actor=request.user,
                )
            except ValidationError as exc:
                for error in exc.message_dict.get("rows", exc.messages):
                    form.add_error(None, error)
            except (MissingWorkbookHeaderError, InvalidFileException, BadZipFile, KeyError) as exc:
                form.add_error(None, str(exc))
            else:
                if dry_run:
                    messages.success(
                        request,
                        _("Validation succeeded: %(count)s rows are ready to import.")
                        % {"count": result.created_items},
                    )
                else:
                    messages.success(
                        request,
                        _("Import completed: %(count)s actions were created.")
                        % {"count": result.created_items},
                    )
                    form = WorkbookImportForm(actor=request.user)
    return render(
        request,
        "imports/workbook_import.html",
        {"form": form, "result": result},
    )
