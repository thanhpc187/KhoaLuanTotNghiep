class Agent:
    def __init__(self, name='', tools=(), handoffs=()):
        self.name, self.tools, self.handoffs = name, list(tools), list(handoffs)
def function_tool(fn):
    return fn
@function_tool
def write_note(text):
    return text
agent = Agent('triage', tools=[write_note])
