from django.urls import path

from . import views as v
from . import views_assignments as asg
from . import views_grades as g
from . import views_lessons as ls
from . import views_materials as mat
from . import views_people as pe
from . import views_programs as pr

urlpatterns = [
    path("students/", v.StudentsView.as_view(), name="students"),
    path("students/<uuid:pk>/", v.StudentDetailView.as_view(), name="student-detail"),
    path("students/<uuid:pk>/transition/", v.StudentTransitionView.as_view(), name="student-transition"),
    path("courses/", v.CoursesView.as_view(), name="courses"),
    path("courses/<uuid:pk>/", v.CourseDetailView.as_view(), name="course-detail"),
    path("groups/", v.GroupsView.as_view(), name="groups"),
    path("groups/<uuid:pk>/", v.GroupDetailView.as_view(), name="group-detail"),
    path("groups/<uuid:pk>/transition/", v.GroupTransitionView.as_view(), name="group-transition"),
    path("groups/<uuid:pk>/students/", v.GroupStudentsView.as_view(), name="group-students"),
    path("enrollments/", v.EnrollmentsView.as_view(), name="enrollments"),
    path("enrollments/<uuid:pk>/close/", v.EnrollmentCloseView.as_view(), name="enrollment-close"),
    path("teachers/", pe.TeachersView.as_view(), name="teachers"),
    path("teachers/<uuid:pk>/", pe.TeacherDetailView.as_view(), name="teacher-detail"),
    path("guardians/", pe.GuardiansView.as_view(), name="guardians"),
    path("guardians/<uuid:pk>/", pe.GuardianDetailView.as_view(), name="guardian-detail"),
    path("guardian-links/", pe.GuardianLinksView.as_view(), name="guardian-links"),
    path("guardian-links/<uuid:pk>/", pe.GuardianLinkDetailView.as_view(), name="guardian-link-detail"),
    path("rooms/", pe.RoomsView.as_view(), name="rooms"),
    path("rooms/<uuid:pk>/", pe.RoomDetailView.as_view(), name="room-detail"),
    path("lesson-schedules/", ls.SchedulesView.as_view(), name="lesson-schedules"),
    path("lesson-schedules/<uuid:pk>/", ls.ScheduleDetailView.as_view(), name="lesson-schedule-detail"),
    path(
        "groups/<uuid:pk>/lessons/generate/", ls.GroupGenerateLessonsView.as_view(), name="lessons-generate"
    ),
    path(
        "groups/<uuid:pk>/attendance-summary/", ls.AttendanceSummaryView.as_view(), name="attendance-summary"
    ),
    path("lessons/", ls.LessonsView.as_view(), name="lessons"),
    path("lessons/<uuid:pk>/", ls.LessonDetailView.as_view(), name="lesson-detail"),
    path("lessons/<uuid:pk>/hold/", ls.LessonHoldView.as_view(), name="lesson-hold"),
    path("lessons/<uuid:pk>/cancel/", ls.LessonCancelView.as_view(), name="lesson-cancel"),
    path("lessons/<uuid:pk>/reschedule/", ls.LessonRescheduleView.as_view(), name="lesson-reschedule"),
    path(
        "lessons/<uuid:pk>/attendance/", ls.LessonAttendanceBulkView.as_view(), name="lesson-attendance-bulk"
    ),
    path("lesson-attendance/", ls.LessonAttendanceListView.as_view(), name="lesson-attendance"),
    path(
        "lesson-attendance/<uuid:pk>/",
        ls.LessonAttendanceDetailView.as_view(),
        name="lesson-attendance-detail",
    ),
    path("assessments/", g.AssessmentsView.as_view(), name="assessments"),
    path("assessments/<uuid:pk>/", g.AssessmentDetailView.as_view(), name="assessment-detail"),
    path("assessments/<uuid:pk>/publish/", g.AssessmentPublishView.as_view(), name="assessment-publish"),
    path("assessments/<uuid:pk>/grades/", g.AssessmentGradesView.as_view(), name="assessment-grades"),
    path(
        "assessments/<uuid:pk>/transition/",
        g.AssessmentTransitionView.as_view(),
        name="assessment-transition",
    ),
    path(
        "assessments/<uuid:pk>/admission/", g.AssessmentAdmissionView.as_view(), name="assessment-admission"
    ),
    path("assessments/<uuid:pk>/retake/", g.AssessmentRetakeView.as_view(), name="assessment-retake"),
    path("groups/<uuid:pk>/final-grades/", g.GroupFinalGradesView.as_view(), name="group-final-grades"),
    path("programs/", pr.ProgramsView.as_view(), name="programs"),
    path("programs/<uuid:pk>/", pr.ProgramDetailView.as_view(), name="program-detail"),
    path("programs/<uuid:pk>/progress/", pr.ProgramProgressView.as_view(), name="program-progress"),
    path("assignments/", asg.AssignmentsView.as_view(), name="assignments"),
    path("assignments/<uuid:pk>/", asg.AssignmentDetailView.as_view(), name="assignment-detail"),
    path("assignments/<uuid:pk>/files/", asg.AssignmentFilesView.as_view(), name="assignment-files"),
    path(
        "assignments/<uuid:pk>/files/<uuid:file_id>/",
        asg.AssignmentFileDetailView.as_view(),
        name="assignment-file",
    ),
    path(
        "assignments/<uuid:pk>/files/<uuid:file_id>/download/",
        asg.AssignmentFileDownloadView.as_view(),
        name="assignment-file-download",
    ),
    path("assignments/<uuid:pk>/submit/", asg.AssignmentSubmitView.as_view(), name="assignment-submit"),
    path("submissions/", asg.SubmissionsView.as_view(), name="submissions"),
    path("submissions/<uuid:pk>/", asg.SubmissionDetailView.as_view(), name="submission-detail"),
    path("submissions/<uuid:pk>/review/", asg.SubmissionReviewView.as_view(), name="submission-review"),
    path(
        "submissions/<uuid:pk>/files/<uuid:file_id>/download/",
        asg.SubmissionFileDownloadView.as_view(),
        name="submission-file-download",
    ),
    path("learning-materials/", mat.MaterialsView.as_view(), name="learning-materials"),
    path("learning-materials/<uuid:pk>/", mat.MaterialDetailView.as_view(), name="learning-material-detail"),
    path(
        "learning-materials/<uuid:pk>/download/",
        mat.MaterialDownloadView.as_view(),
        name="learning-material-download",
    ),
    path("grades/", g.GradesView.as_view(), name="grades"),
    path("grades/<uuid:pk>/", g.GradeDetailView.as_view(), name="grade-detail"),
    path("grades/<uuid:pk>/history/", g.GradeHistoryView.as_view(), name="grade-history"),
]
