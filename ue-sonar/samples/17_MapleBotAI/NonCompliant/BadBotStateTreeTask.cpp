// Category 17: MapleBot / AI — NON-COMPLIANT StateTree Task (triggers UE-AI-003)
void FBadBotStateTreeTask::EnterState(AActor* AgentActor, UCharacterMovementComponent* MoveComp) const
{
    AGamePlayerCharacter* Hero = Cast<AGamePlayerCharacter>(AgentActor);
    if (IsValid(Hero) && IsValid(MoveComp))
    {
        MoveComp->SetMaxWalkSpeed(900.0f);
    }
}
