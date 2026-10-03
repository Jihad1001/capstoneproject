from fastapi import FastAPI
from pydantic import BaseModel
from capstoneproject.search.search_engine import search_information

app = FastAPI()


@app.get("/")
def home():
    return {
        "project": "Sohoj Jibon",
        "message": "Sohoj Jibon AI Backend is working!"
    }


class UserGoal(BaseModel):
    goal: str


@app.post("/goal")
def receive_goal(user_goal: UserGoal):
    return {
        "message": "Goal received successfully",
        "goal": user_goal.goal
    }


@app.get("/search")
def search(query: str):
    return search_information(query)

    