from .admin import bp as admin_bp
from .auth import bp as auth_bp
from .student import bp as student_bp
from .teacher import bp as teacher_bp

__all__ = ["admin_bp", "auth_bp", "student_bp", "teacher_bp"]
