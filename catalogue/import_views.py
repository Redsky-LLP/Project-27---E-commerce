import csv
import uuid
from collections import Counter

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.models import MerchantPermission

from .import_forms import CommitForm, PreviewForm
from .import_services import HEADER, MAX_CSV_BYTES, authorize_import, commit_import, preview_import
from .models import ImportBatch, ImportBatchState, ImportRowState
from .services import CatalogueConflict, CatalogueInvalid


def _batch(member, batch_id):
    return get_object_or_404(ImportBatch, pk=batch_id, store_id=member.store_id, actor=member)


def _strict_fields(request, form):
    return (
        not (set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"})
        and all(len(request.POST.getlist(key)) <= 1 for key in form.fields)
    )


def _summary(rows):
    counts = Counter(row.state for row in rows)
    return {
        "total": len(rows), "eligible": sum(row.preview_eligible for row in rows),
        "ready": counts[ImportRowState.READY], "rejected": counts[ImportRowState.REJECTED],
        "committed": counts[ImportRowState.COMMITTED], "conflict": counts[ImportRowState.CONFLICT],
        "staged_quantity": sum((row.requested_quantity or 0) for row in rows if row.preview_eligible),
        "committed_quantity": sum(row.committed_quantity for row in rows),
    }


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def index(request):
    member = authorize_import(request.user)
    error = ""
    status = 200
    if request.method == "POST":
        form = PreviewForm(request.POST, request.FILES)
        if not _strict_fields(request, form) or set(request.FILES) != {"csv_file"} or len(request.FILES.getlist("csv_file")) != 1:
            error, status = "Unexpected import fields.", 400
        elif form.is_valid():
            upload = form.cleaned_data["csv_file"]
            if upload.size > MAX_CSV_BYTES:
                error, status = "CSV exceeds the synthetic file size limit.", 400
            else:
                try:
                    batch = preview_import(request.user, form.cleaned_data["operation_id"], upload.read(MAX_CSV_BYTES + 1))
                except CatalogueInvalid as exc:
                    error, status = str(exc), 400
                except CatalogueConflict as exc:
                    error, status = str(exc), 409
                else:
                    return redirect("merchant-import-detail", batch_id=batch.pk)
        else:
            error, status = "Correct the marked fields.", 400
    else:
        form = PreviewForm(initial={"operation_id": uuid.uuid4()})
    history = Paginator(
        ImportBatch.objects.filter(store_id=member.store_id, actor=member).order_by("-created_at", "pk"), 25,
    ).get_page(request.GET.get("page"))
    return render(request, "catalogue/import_index.html", {
        "form": form, "error": error, "header": ",".join(HEADER), "history": history,
    }, status=status)


@never_cache
@require_safe
@login_required
def detail(request, batch_id):
    member = authorize_import(request.user)
    batch = _batch(member, batch_id)
    rows = list(batch.rows.order_by("row_number"))
    summary = _summary(rows)
    grants = set(member.grants.values_list("permission", flat=True))
    pricing_required = any(row.state == ImportRowState.READY and row.payload.get("regular_price") for row in rows)
    stock_required = any(row.state == ImportRowState.READY and row.requested_quantity for row in rows)
    may_commit = (
        batch.state == ImportBatchState.VALIDATED
        and MerchantPermission.CATALOGUE_EDIT in grants
        and (not pricing_required or MerchantPermission.CATALOGUE_PRICE in grants)
        and (not stock_required or {MerchantPermission.STOCK_VIEW, MerchantPermission.STOCK_ADJUST} <= grants)
    )
    form = CommitForm(initial={
        "operation_id": uuid.uuid4(), "expected_revision": batch.revision, "fingerprint": batch.fingerprint,
    })
    return render(request, "catalogue/import_detail.html", {
        "batch": batch, "summary": summary, "page": Paginator(rows, 50).get_page(request.GET.get("page")),
        "may_commit": may_commit, "form": form,
    })


@never_cache
@require_POST
@login_required
def commit(request, batch_id):
    member = authorize_import(request.user, commit=True)
    batch = _batch(member, batch_id)
    form = CommitForm(request.POST)
    if not _strict_fields(request, form) or not form.is_valid():
        return HttpResponse("Invalid import confirmation.", status=400)
    try:
        commit_import(request.user, batch.pk, **form.cleaned_data)
    except CatalogueInvalid as error:
        return HttpResponse(str(error), content_type="text/plain; charset=utf-8", status=400)
    except CatalogueConflict as error:
        return render(request, "catalogue/import_conflict.html", {
            "batch": batch, "error": str(error),
        }, status=409)
    return redirect("merchant-import-detail", batch_id=batch.pk)


def _spreadsheet_safe(value):
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


@never_cache
@require_safe
@login_required
def row_report(request, batch_id):
    member = authorize_import(request.user)
    batch = _batch(member, batch_id)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="synthetic-import-{batch.pk}-rows.csv"'
    writer = csv.writer(response)
    writer.writerow([
        "row_number", "sku", "state", "requested_quantity", "committed_quantity", "row_issues",
        "product_slug", "regular_price_inr", "proposed_sale_price_inr", "created_variant_id",
    ])
    for row in batch.rows.order_by("row_number"):
        writer.writerow([_spreadsheet_safe(value) for value in (
            row.row_number, row.sku, row.state, row.requested_quantity,
            row.committed_quantity, "; ".join(row.errors),
            row.payload.get("product_slug", ""), row.payload.get("regular_price", ""),
            row.payload.get("sale_price", ""), row.variant_id,
        )])
    return response
