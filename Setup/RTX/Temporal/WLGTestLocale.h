#pragma once

#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
#include "Engine/Engine.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Internationalization/TextLocalizationManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/CoreDelegates.h"
#endif

// UE 5.9 compares localizable FText and formatted numbers with literal English
// strings in three synchronous Core tests. Keep all assertions enabled.
struct FWLGTestLocale
{
#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
    FInternationalization::FCultureStateSnapshot Saved;
    TSet<FString> Pending;
    bool bSaved = false;

    void Begin(FAutomationTestBase* Test)
    {
        if (!Test || bSaved || !IsInGameThread()) return;
        static const TArray<FString> EnglishTests = {
            TEXT("FUnifiedErrorTest_CreateErrorMessage"),
            TEXT("FUnifiedErrorTest_CreateErrorMessageWithContext"),
            TEXT("FStructuredLogFormatTest")
        };
        const FString Name = Test->GetTestName();
        if (!EnglishTests.Contains(Name)) return;

        auto& I18N = FInternationalization::Get();
        if (I18N.GetCurrentLanguage()->GetName() == TEXT("en") &&
            I18N.GetCurrentLocale()->GetName() == TEXT("en")) return;

        // RunSmokeTests runs synchronously before GEngine exists. Share one
        // resource reload across the startup batch. Later runs are isolated.
        Pending.Add(Name);
        if (!GEngine && !IsRunningCommandlet())
        {
            for (const FString& Other : EnglishTests)
            {
                if (FAutomationTestFramework::Get().ContainsTest(Other)) Pending.Add(Other);
            }
        }
        Saved = {};
        I18N.BackupCultureState(Saved);
        bSaved = true;
        I18N.SetCurrentLanguageAndLocale(TEXT("en"));
        FTextLocalizationManager::Get().WaitForAsyncTasks();
    }

    void End(FAutomationTestBase* Test)
    {
        if (bSaved && Test && Pending.Remove(Test->GetTestName()) && Pending.IsEmpty()) Restore();
    }

    void Restore()
    {
        if (!bSaved) return;
        Pending.Reset();
        bSaved = false;
        FInternationalization::Get().RestoreCultureState(Saved);
        FTextLocalizationManager::Get().WaitForAsyncTasks();
    }
#endif

    void Start()
    {
#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
        auto& Tests = FAutomationTestFramework::Get();
        Tests.OnTestStartEvent.AddRaw(this, &FWLGTestLocale::Begin);
        Tests.OnTestEndEvent.AddRaw(this, &FWLGTestLocale::End);
        // Also restore if an engine update filters one of the registered tests.
        FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FWLGTestLocale::Restore);
#endif
    }

    void Stop()
    {
#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS
        auto& Tests = FAutomationTestFramework::Get();
        Tests.OnTestStartEvent.RemoveAll(this);
        Tests.OnTestEndEvent.RemoveAll(this);
        FCoreDelegates::GetOnPostEngineInit().RemoveAll(this);
        Restore();
#endif
    }
};
