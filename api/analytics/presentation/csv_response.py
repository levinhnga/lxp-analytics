from __future__ import annotations

from fastapi import Response

from api.analytics.domain.csv import rows_to_csv


def csv_response(filename: str, rows: list[dict]) -> Response:
    return Response(
        rows_to_csv(rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
