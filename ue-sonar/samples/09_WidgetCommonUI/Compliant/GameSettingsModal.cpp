// Category 09: Widgets & CommonUI — COMPLIANT Reference
// Uses UCommonActivatableWidget::GetDesiredInputConfig, binds MVVM ViewModel only, no NativeTick polling.
#include "CommonActivatableWidget.h"

TOptional<FUIInputConfig> UGameSettingsModal::GetDesiredInputConfig() const
{
    return FUIInputConfig(ECommonInputMode::Menu, EMouseCaptureMode::NoCapture);
}
