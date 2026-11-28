def password_game():
    print("sifre qoyma ekrani")
    secret_password = input("parolu qoy: ")

    print("\n" * 60)

    max_attempts = 5
    attempts_left = max_attempts

    print("=== parol texmin oyunu ===")
    print(f"umumi {max_attempts} hakkin var. parolu tap!\n")

    while attempts_left > 0:
        guess = input(f"[{attempts_left} can kaldı] Tahmininiz: ")

        if guess == secret_password:
            print("\nUy lele tapdin")
            return
        else:
            attempts_left -= 1
            if attempts_left > 0:
                print("❌ Yanlsidii yene yxola.\n")
            else:
                print("\n💀 day canun qalamdi.")
                print(f"dogru parol budu: {secret_password}")

if __name__ == "__main__":
    password_game()