"""
Views — HTTP сұраулар өңдеушілері.

Маршруттар:
    /                    → index_view      — бас бет (жүктеу формасы)
    /process/<id>/       → process_view    — файлды өңдеу
    /results/<id>/       → results_view    — нәтижені браузерде көрсету
    /download/<id>/      → download_view   — нәтижені жүктеп алу
    /history/            → history_view    — жүктелген файлдар тарихы
"""

import time
import os
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.contrib import messages

from .models import UploadedFile, ProcessingResult
from .forms import FileUploadForm, ProcessingOptionsForm
from .utils.file_loader import load_file_to_dataframe
from .utils.result_exporter import export_result_as_csv, export_result_as_json

# Студент іске асыратын функциялар:
from .utils.data_cleaner import (
    get_shape,
    get_null_info,
    get_numeric_stats,
    get_top_values,
    clean_data,
)


# ═══════════════════════════════════════════════════════════════════════
# БАС БЕТ — файл жүктеу
# ═══════════════════════════════════════════════════════════════════════

def index_view(request):
    """
    GET  → файл жүктеу формасын көрсетеді.
    POST → файлды қабылдап, дерекқорға сақтайды, process_view-ке бағыттайды.
    """
    if request.method == 'POST':
        form = FileUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file_obj = request.FILES['file']

            # UploadedFile моделіне сақтау
            record = UploadedFile(
                file=uploaded_file_obj,
                original_name=uploaded_file_obj.name,
                file_size=uploaded_file_obj.size,
            )
            record.save()

            messages.success(request, f'Файл сәтті жүктелді: {record.original_name}')
            # Өңдеу бетіне бағыттау
            return redirect('process', file_id=record.pk)
        else:
            messages.error(request, 'Файл жүктеу қатесі. Форманы тексеріңіз.')
    else:
        form = FileUploadForm()

    context = {
        'form': form,
        'recent_files': UploadedFile.objects.all()[:5],
    }
    return render(request, 'dataprocessor/index.html', context)


# ═══════════════════════════════════════════════════════════════════════
# ӨҢДЕУ — data_cleaner функцияларын шақыру
# ═══════════════════════════════════════════════════════════════════════

def process_view(request, file_id: int):
    """
    GET  → өңдеу параметрлерін таңдау формасын көрсетеді.
    POST → файлды оқып, data_cleaner функцияларын шақырып, нәтижені сақтайды.
    """
    file_record = get_object_or_404(UploadedFile, pk=file_id)

    if request.method == 'POST':
        options_form = ProcessingOptionsForm(request.POST)
        if options_form.is_valid():
            opts = options_form.cleaned_data
            start_time = time.time()

            try:
                # 1. Файлды жүктеп DataFrame-ге айналдыру
                file_path = file_record.file.path
                df = load_file_to_dataframe(file_path, file_record.file_type)

                # Деректерді тазалау (қосымша)
                original_df = df.copy()

                cleaned_df = clean_data(df)

                # 2. Нәтиже объектін дайындау
                before = {}
                after = {}

                # ТЗ 2.2 — Жол/баған саны
                if opts.get('show_shape'):
                    before['shape'] = get_shape(original_df)
                    after['shape'] = get_shape(cleaned_df)

                # ТЗ 2.2 — Null мәндер
                if opts.get('show_nulls'):
                    before["null_info"] = get_null_info(original_df)
                    after["null_info"] = get_null_info(cleaned_df)

                # ТЗ 2.2 — Сандық статистика
                if opts.get('show_stats'):
                    before["numeric_stats"] = get_numeric_stats(original_df)
                    after["numeric_stats"] = get_numeric_stats(cleaned_df)

                # ТЗ 2.2 — Top-N мәндер
                if opts.get('show_top_values'):
                    top_n = opts.get('top_n') or 5
                    before["top_values"] = get_top_values(original_df, top_n=top_n)
                    after["top_values"] = get_top_values(cleaned_df, top_n=top_n)

                elapsed = time.time() - start_time

                # 3. ProcessingResult дерекқорға сақтау
                shape = after.get('shape', {})
                null_info = after.get('null_info', {})
                numeric = after.get('numeric_stats', {})
                top_vals = after.get('top_values', {})

                ProcessingResult.objects.update_or_create(
                    uploaded_file=file_record,
                    defaults={
                        'row_count':      shape.get('row_count'),
                        'column_count':   shape.get('column_count'),
                        'column_names':   shape.get('column_names'),
                        'null_counts':    null_info.get('null_counts'),
                        'total_nulls':    null_info.get('total_nulls'),
                        'numeric_stats':  numeric or None,
                        'top_values':     top_vals or None,
                        'processing_time': round(elapsed, 3),
                        'error_message':  '',
                    }
                )

                file_record.is_processed = True
                file_record.save()

                request.session['before_data'] = before
                request.session['after_data'] = after

                messages.success(request, f'Өңдеу аяқталды! ({elapsed:.2f} сек)')
                return redirect('results', file_id=file_id)

            except NotImplementedError as e:
                messages.error(request, f'Функция әлі іске асырылмаған: {e}')
            except Exception as e:
                # Қатені дерекқорға жазу
                ProcessingResult.objects.update_or_create(
                    uploaded_file=file_record,
                    defaults={'error_message': str(e)}
                )
                messages.error(request, f'Өңдеу кезінде қате: {e}')

    else:
        options_form = ProcessingOptionsForm()

    context = {
        'file_record': file_record,
        'options_form': options_form,
    }
    return render(request, 'dataprocessor/process.html', context)


# ═══════════════════════════════════════════════════════════════════════
# НӘТИЖЕЛЕР — браузерде көрсету
# ═══════════════════════════════════════════════════════════════════════

def results_view(request, file_id: int):
    """
    Отображает результаты обработки в виде таблиц (до/после).
    """
    file_record = get_object_or_404(UploadedFile, pk=file_id)
    result = get_object_or_404(ProcessingResult, uploaded_file=file_record)

    before_data = request.session.get('before_data')
    after_data = request.session.get('after_data')

    comparison_nulls = []
    comparison_numeric = []
    comparison_shape = {}

    if before_data and after_data:
        # --- Пропуски ---
        before_nulls = before_data.get("null_info", {}).get("null_counts", {})
        after_nulls = after_data.get("null_info", {}).get("null_counts", {})
        for col in before_nulls:
            comparison_nulls.append({
                "col": col,
                "before": before_nulls.get(col, 0),
                "after": after_nulls.get(col, 0),
            })

        # --- Числовая статистика ---
        before_stats = before_data.get("numeric_stats", {}).get("stats", {})
        after_stats = after_data.get("numeric_stats", {}).get("stats", {})
        for col, stats in before_stats.items():
            for metric, value in stats.items():
                comparison_numeric.append({
                    "col": col,
                    "metric": metric,
                    "before": value,
                    "after": after_stats.get(col, {}).get(metric),
                })

        # --- Shape ---
        comparison_shape = {
            "rows_before": before_data.get("shape", {}).get("rows"),
            "rows_after": after_data.get("shape", {}).get("rows"),
            "cols_before": before_data.get("shape", {}).get("columns"),
            "cols_after": after_data.get("shape", {}).get("columns"),
        }

    context = {
        "file_record": file_record,
        "result": result,
        "before_data": before_data,
        "after_data": after_data,
        "comparison_nulls": comparison_nulls,
        "comparison_numeric": comparison_numeric,
        "comparison_shape": comparison_shape,
        "download_form": ProcessingOptionsForm(),
    }
    return render(request, "dataprocessor/results.html", context)


# ═══════════════════════════════════════════════════════════════════════
# ЖҮКТЕП АЛУ — CSV немесе JSON
# ═══════════════════════════════════════════════════════════════════════

def download_view(request, file_id: int):
    """
    Нәтижені CSV немесе JSON форматында жүктеп алуды қамтамасыз етеді.
    ТЗ 2.3 — Нәтижені жүктеп алуға болады.

    Query параметрі: ?format=csv немесе ?format=json
    """
    file_record = get_object_or_404(UploadedFile, pk=file_id)
    result = get_object_or_404(ProcessingResult, uploaded_file=file_record)

    fmt = request.GET.get('format', 'csv').lower()

    if fmt == 'json':
        content = export_result_as_json(result)
        content_type = 'application/json'
        filename = f'result_{file_record.pk}.json'
    else:
        content = export_result_as_csv(result)
        content_type = 'text/csv; charset=utf-8'
        filename = f'result_{file_record.pk}.csv'

    response = HttpResponse(content, content_type=content_type)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# ═══════════════════════════════════════════════════════════════════════
# ТАРИХ — барлық жүктелген файлдар
# ═══════════════════════════════════════════════════════════════════════

def history_view(request):
    """Жүктелген файлдар тарихын тізімдейді."""
    files = UploadedFile.objects.all()
    return render(request, 'dataprocessor/history.html', {'files': files})
