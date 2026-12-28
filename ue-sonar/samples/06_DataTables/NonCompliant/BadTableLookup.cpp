// Category 06: DataTables — NON-COMPLIANT Source
// Triggers: UE-DT-001 (unchecked FindRow-> deref), UE-DT-002 (GetAllRows in Tick)
#include "Engine/DataTable.h"

float UBadTableLookup::GetPowerUnsafely(const UDataTable* Table, FName RowName)
{
    // VIOLATION(UE-DT-001): Unchecked FindRow-> deref crashes if row renamed/removed
    return Table->FindRow<FGameSkillRow>(RowName, TEXT("Unsafe"))->BasePower;
}

void UBadTableLookup::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    TArray<FGameSkillRow*> Rows;
    // VIOLATION(UE-DT-002): O(N) GetAllRows allocation inside hot TickComponent
    SkillTable->GetAllRows<FGameSkillRow>(TEXT("HotTick"), Rows);
}
