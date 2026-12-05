class Agent:
    def __init__(self, name='', tools=(), handoffs=()):
        self.name, self.tools, self.handoffs = name, list(tools), list(handoffs)
agent = Agent('triage')
