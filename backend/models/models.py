from django.db import models
from django.contrib.auth.models import User

class MMSUser(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE, related_name='mmsuser')

class Organization(models.Model):
    name = models.CharField(max_length=255, unique=True)
    id = models.AutoField(primary_key=True)

class OrganizationPermission(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    user = models.ForeignKey(MMSUser, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['organization', 'user'],
                name='user_in_org',
            )
        ]

class Meeting(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='meetings')
    quorum = models.IntegerField()
    scheduled_start = models.IntegerField()
    actual_start = models.IntegerField(default=0)
    scheduled_end = models.IntegerField()
    actual_end = models.IntegerField(default=0)
    end_reason = models.CharField(max_length=255, null=True)

    @property
    def has_ended(self):
        return self.actual_end != 0

class Motion(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE)
    passed = models.BooleanField(default=False)
    binding = models.BooleanField(default=True)
    deletable = models.BooleanField(default=False)
    called_by = models.ForeignKey(MMSUser, on_delete=models.SET_NULL, null=True, blank=True)
    called_at = models.IntegerField(default=0)
    text = models.TextField()
    notes = models.TextField()
    invalid = models.BooleanField(default=False)

    votes_total = models.IntegerField(default=0)
    votes_for = models.IntegerField(default=0)
    votes_abstain = models.IntegerField(default=0)
    votes_against = models.IntegerField(default=0)

    deleted_by = models.ForeignKey('Motion', on_delete=models.SET_NULL, null=True, blank=True)

    def call(self, user, time):
        if self.called_at != 0:
            return
        self.called_by = user
        self.called_at = time
        self.votes_total = len(self.votes.all())
        self.votes_for = len(self.votes.filter(vote_code=1))
        self.votes_abstain = len(self.votes.filter(vote_code=2))
        self.votes_against = len(self.votes.filter(vote_code=3))
        self.save()

    def delete_votes(self, motion):
        if not self.deletable:
            return
        self.deleted_by = motion
        self.save()
        if self.deleted_by.passed:
            self.votes.all().update(vote_code=4)

class MotionAmendment(models.Model):
    amended_motion = models.ForeignKey(Motion, on_delete=models.CASCADE, related_name='amendments')
    mover = models.ForeignKey(MMSUser, on_delete=models.SET_NULL, null=True, related_name='mover_set') # Allows null in case of user deletion
    seconder = models.ForeignKey(MMSUser, on_delete=models.SET_NULL, null=True, related_name='seconder_set')
    original_text = models.TextField()
    new_text = models.TextField()
    amendment_motion = models.ForeignKey(Motion, on_delete=models.CASCADE)

class Vote(models.Model):
    user = models.ForeignKey(MMSUser, on_delete=models.CASCADE, related_name='votes')
    motion = models.ForeignKey(Motion, on_delete=models.CASCADE, related_name='votes')
    # 0 = unknown, 1 = for, 2 = abstain, 3 = against, 4 = deleted
    vote_code = models.IntegerField()
    timestamp = models.IntegerField()

class Attendance(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE)
    user = models.ForeignKey(MMSUser, on_delete=models.CASCADE)
    attended = models.BooleanField(default=False)
    present = models.BooleanField(default=False)
    late = models.BooleanField(default=False)
    
    def duration_in_meeting(self, meeting_end):
        total = 0
        last_present_timestamp = 0
        for action in self.actions.all().order_by('timestamp'):
            if action.timestamp > meeting_end:
                break
            if action.new_present:
                last_present_timestamp = action.timestamp
            else:
                total += action.timestamp - last_present_timestamp
                last_present_timestamp = 0
        if last_present_timestamp != 0:
            total += meeting_end
        return total

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['meeting', 'user'],
                name='user_in_meeting',
            )
        ]

class AttendanceAction(models.Model):
    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE, related_name='actions')
    marker = models.ForeignKey(MMSUser, on_delete=models.SET_NULL, null=True) # Allowed to be null in case marker user is deleted
    prev_present = models.BooleanField()
    new_present = models.BooleanField()
    prev_late = models.BooleanField()
    new_late = models.BooleanField()
    prev_attended = models.BooleanField()
    new_attended = models.BooleanField()
    timestamp = models.IntegerField()

class MeetingEvent(models.Model):
    text = models.TextField()
    user = models.ForeignKey(MMSUser, on_delete=models.CASCADE)
    timestamp = models.IntegerField()
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE)
    attendance = models.ForeignKey(Attendance, on_delete=models.SET_NULL, null=True, blank=True)
    motion = models.ForeignKey(Motion, on_delete=models.SET_NULL, null=True, blank=True)
    amendment = models.ForeignKey(MotionAmendment, on_delete=models.SET_NULL, null=True, blank=True)
    vote = models.ForeignKey(Vote, on_delete=models.SET_NULL, null=True, blank=True)
