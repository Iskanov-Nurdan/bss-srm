from django.urls import path

from . import views as v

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
]
