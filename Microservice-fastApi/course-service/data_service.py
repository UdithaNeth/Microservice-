# course-service/data_service.py
from models import Course


class CourseMockDataService:
    def __init__(self):
        self.courses = [
            Course(id=1, title="Introduction to Computer Science", description="Fundamentals of programming and computational thinking.", credits=3, instructor="Dr. Alice Johnson"),
            Course(id=2, title="Data Structures and Algorithms", description="Study of fundamental data structures including arrays, linked lists, trees, and graphs.", credits=4, instructor="Prof. Bob Smith"),
            Course(id=3, title="Database Management Systems", description="Relational and non-relational databases, SQL, normalization, and transactions.", credits=3, instructor="Dr. Carol White"),
            Course(id=4, title="Operating Systems", description="Process management, memory management, file systems, and concurrency.", credits=4, instructor="Prof. David Brown"),
            Course(id=5, title="Software Engineering", description="Software development life cycle, design patterns, testing, and agile methodologies.", credits=3, instructor="Dr. Eva Martinez"),
        ]
        self.next_id = 6

    def get_all_courses(self):
        return self.courses

    def get_course_by_id(self, course_id: int):
        return next((c for c in self.courses if c.id == course_id), None)

    def add_course(self, course_data):
        new_course = Course(id=self.next_id, **course_data.model_dump())
        self.courses.append(new_course)
        self.next_id += 1
        return new_course

    def update_course(self, course_id: int, course_data):
        course = self.get_course_by_id(course_id)
        if course:
            update_data = course_data.model_dump(exclude_unset=True)
            for key, value in update_data.items():
                setattr(course, key, value)
            return course
        return None

    def delete_course(self, course_id: int):
        course = self.get_course_by_id(course_id)
        if course:
            self.courses.remove(course)
            return True
        return False
