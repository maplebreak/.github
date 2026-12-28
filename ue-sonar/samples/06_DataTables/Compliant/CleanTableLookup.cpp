// Category 06: DataTables — COMPLIANT Reference
// Always null-checks FindRow<T>() and caches table lookups outside Tick/hot paths.
#include "Engine/DataTable.h"

float UCleanTableLookup::GetBasePower(const UDataTable* Table, FName RowName)
{
    if (!IsValid(Table))
    {
        return 0.0f;
    }
    if (const FGameSkillRow* Row = Table->FindRow<FGameSkillRow>(RowName, TEXT("GetBasePower")))
    {
        return Row->BasePower;
    }
    return 0.0f;
}
