class AVPlayer:
    def __init__(self): self.played = []
    def play_tags(self, tags): self.played.append(list(tags))
av_player = AVPlayer()
