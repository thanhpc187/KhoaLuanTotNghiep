import asyncio
class Agent:
    def __init__(self, role='', tools=()):
        self.role, self.tools = role, list(tools)
class Crew:
    def __init__(self, agents=()):
        self.agents = list(agents)
async def build_crew():
    return Crew(agents=[Agent('R')])
