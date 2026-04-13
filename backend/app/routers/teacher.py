"""
Teacher router — /api/teacher/*.

Handles student roster, progress analytics, assignments,
CEFR overrides, report generation, and broadcasts.
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/roster")
async def get_roster():
    """
    Get all students with summary statistics.
    Returns: list of students with CEFR level, streak, session count.
    """
    return {"message": "roster endpoint — implementation pending"}


@router.get("/student/{student_id}")
async def get_student_detail(student_id: str):
    """
    Get full detail for a specific student.
    Returns: profile, CEFR history, error analytics, badges.
    """
    return {"message": "student detail endpoint — implementation pending"}


@router.get("/student/{student_id}/sessions")
async def get_student_sessions(student_id: str):
    """
    Get session history with transcripts for a student.
    Returns: paginated list of sessions with messages.
    """
    return {"message": "student sessions endpoint — implementation pending"}


@router.get("/student/{student_id}/errors")
async def get_student_errors(student_id: str):
    """
    Get error analytics for a specific student.
    Returns: error counts by category, fossilised errors, trends.
    """
    return {"message": "student errors endpoint — implementation pending"}


@router.post("/assign")
async def create_assignment():
    """
    Create a new assignment for a student or group.
    Returns: created assignment object.
    """
    return {"message": "create assignment endpoint — implementation pending"}


@router.put("/assign/{assignment_id}")
async def update_assignment(assignment_id: str):
    """
    Update an existing assignment.
    Returns: updated assignment object.
    """
    return {"message": "update assignment endpoint — implementation pending"}


@router.delete("/assign/{assignment_id}")
async def delete_assignment(assignment_id: str):
    """
    Delete an assignment.
    Returns: confirmation of deletion.
    """
    return {"message": "delete assignment endpoint — implementation pending"}


@router.post("/override-cefr")
async def override_cefr():
    """
    Manually override a student's confirmed CEFR level.
    Requires a reason note of ≥20 characters.
    Returns: updated student with new CEFR level and assessment record.
    """
    return {"message": "override cefr endpoint — implementation pending"}


@router.get("/report/student/{student_id}")
async def generate_student_report(student_id: str):
    """
    Generate or download a PDF progress report for a student.
    Returns: PDF file stream.
    """
    return {"message": "student report endpoint — implementation pending"}


@router.get("/report/class")
async def download_class_report():
    """
    Download a CSV overview of all students.
    Returns: CSV file with one row per student.
    """
    return {"message": "class report endpoint — implementation pending"}


@router.post("/broadcast")
async def send_broadcast():
    """
    Send a broadcast message to all students.
    Returns: broadcast record with recipient count.
    """
    return {"message": "broadcast endpoint — implementation pending"}
