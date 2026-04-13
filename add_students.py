import random
from main import SessionLocal, Student

names = [
    "Aarav Sharma", "Isha Patel", "Rohan Gupta", "Ananya Singh", "Karan Mehta",
    "Priya Nair", "Aditya Verma", "Sneha Kulkarni", "Aman Joshi", "Nisha Reddy",
    "Vikram Rao", "Meera Iyer", "Rahul Das", "Simran Kaur", "Arjun Malhotra",
    "Tanya Kapoor", "Devansh Chawla", "Pooja Sinha", "Neha Chopra", "Kritika Jain",
    "Ritika Shah", "Harsh Vyas", "Maya Nair", "Shivam Desai", "Anjali Bose"
]

departments = [
    "Computer Science", "Engineering", "Mathematics", "Physics", "Chemistry",
    "Biology", "Economics", "Psychology", "Literature", "History"
]


def add_random_students(count=20):
    db = SessionLocal()
    try:
        db.query(Student).delete()
        db.commit()

        for _ in range(count):
            student = Student(
                name=random.choice(names),
                age=random.randint(18, 25),
                department=random.choice(departments),
                marks=round(random.uniform(40, 100), 2)
            )
            db.add(student)
        db.commit()
        print(f"Successfully added {count} random students to the database.")
    except Exception as exc:
        db.rollback()
        print("Failed to add students:", exc)
    finally:
        db.close()


if __name__ == "__main__":
    add_random_students()